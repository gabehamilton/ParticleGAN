"""Recipe-owned discrete control laws for the GAN learning-rate command.

The plant is the public trainer step. The measurement is the detached critic
payoff gap ``mean(D(fake)) - mean(D(real))``, normalized by a checkpointed
running RMS. The actuator is a temporary multiplier on the critic learning
rate and on generator-side network groups. The latent table is not scaled.

``none`` is not constructed. Every other law uses one global, untuned gain
set. Generator-phase observations update the state and the generator scale
for the current step. The critic scale from that update is applied on the
next critic step, except anti-windup, which cuts the critic step immediately
when the current critic gradients are saturated. Caller-owned loops that do
not call these hooks must reject a non-``none`` law rather than drop it.
"""
import math
from copy import deepcopy

LAWS = (
    "none",
    "pid",
    "lead",
    "lag",
    "notch",
    "reset_integral",
    "anti_windup",
    "cascade",
    "sliding_boundary",
    "event_deadzone",
    "singular_ttur",
)

SCALE_MIN = 0.25
SCALE_MAX = 4.0
MEASUREMENT_LIMIT = 8.0
STATE_LIMIT = 8.0

# One declared configuration. These are not a per-task search.
PID_KP, PID_KI, PID_KD = 0.5, 0.05, 0.2
PID_DERIV_BETA = 0.8
PID_INTEGRAL_LIMIT = 2.0
LEAD_ALPHA, LEAD_BETA, LEAD_GAMMA, LEAD_GAIN = 0.8, 0.4, 3.0, 0.5
LAG_ALPHA, LAG_BETA, LAG_GAMMA, LAG_GAIN = 0.6, 0.9, 0.5, 0.35
NOTCH_RHO, NOTCH_GAIN = 0.8, 0.6
RESET_INTEGRAL_LIMIT, RESET_GAIN = 4.0, 0.25
ANTI_LOGIT, ANTI_GRAD_RMS = 2.0, 1e-3
ANTI_INTEGRAL_LIMIT, ANTI_GAIN, ANTI_SCALE, ANTI_LEAK = 4.0, 0.3, 0.5, 0.5
CASCADE_BETA, CASCADE_OUTER, CASCADE_INNER = 0.95, 0.8, 0.4
CASCADE_RATIO_MIN, CASCADE_RATIO_MAX = 0.5, 2.0
SLIDING_PHI, SLIDING_GAIN = 0.25, 0.6
DEADZONE_ENTER, DEADZONE_EXIT, DEADZONE_WARMUP = 0.15, 0.30, 40
TTUR_GAIN = 1.5

_PACKET_KEYS = (
    "count", "e_prev", "rms2", "integral", "deriv", "filt_u",
    "e1", "e2", "y1", "y2", "e_slow", "d_norm", "g_norm",
    "saturated", "deadzone", "d_scale", "g_scale", "e_hat",
)


def _clip(value, low, high):
    return min(high, max(low, value))


def _scale(value):
    return _clip(value, SCALE_MIN, SCALE_MAX)


def initial_packet():
    return {
        "count": 0,
        "e_prev": None,
        "rms2": 0.0,
        "integral": 0.0,
        "deriv": 0.0,
        "filt_u": 0.0,
        "e1": 0.0,
        "e2": 0.0,
        "y1": 0.0,
        "y2": 0.0,
        "e_slow": 0.0,
        "d_norm": 0.0,
        "g_norm": 0.0,
        "saturated": False,
        "deadzone": False,
        "d_scale": 1.0,
        "g_scale": 1.0,
        "e_hat": 0.0,
    }


def _measure(error, packet):
    if not math.isfinite(error):
        raise ValueError("control law requires a finite payoff gap")
    rms2 = error * error if packet["count"] == 0 else 0.95 * packet["rms2"] + 0.05 * error * error
    measured = error / math.sqrt(rms2 + 1e-8)
    return rms2, _clip(measured, -MEASUREMENT_LIMIT, MEASUREMENT_LIMIT)


def update_command(law, packet, error, *, saturated, d_norm, g_norm):
    """Return the next packet and the generator scale for this observation.

    ``packet["d_scale"]`` is the critic multiplier for the following critic step.
    """
    if law not in LAWS or law == "none":
        raise ValueError("unknown control law")
    if type(saturated) is not bool or any(
            type(value) not in (int, float) or not math.isfinite(value) or value < 0
            for value in (d_norm, g_norm)):
        raise ValueError("control law requires finite nonnegative gradient norms")
    state = dict(packet)
    rms2, measured = _measure(error, state)
    previous = state["e_prev"]
    integral = state["integral"]
    deriv = state["deriv"]
    filt = state["filt_u"]
    generator_scale = 1.0
    critic_scale = 1.0

    if law == "pid":
        raw = 0.0 if previous is None else measured - previous
        deriv = PID_DERIV_BETA * deriv + (1.0 - PID_DERIV_BETA) * raw
        integral = _clip(integral + measured, -PID_INTEGRAL_LIMIT, PID_INTEGRAL_LIMIT)
        command = PID_KP * measured + PID_KI * integral + PID_KD * deriv
        generator_scale = _scale(1.0 - command)
        critic_scale = _scale(1.0 + command)
    elif law == "lead":
        # DC gain 1, high-frequency gain 3. First sample holds the command at 0.
        if previous is not None:
            filt = _clip(LEAD_BETA * filt + LEAD_GAMMA * (measured - LEAD_ALPHA * previous),
                         -STATE_LIMIT, STATE_LIMIT)
        generator_scale = _scale(1.0 - LEAD_GAIN * filt)
        critic_scale = _scale(1.0 + LEAD_GAIN * filt)
    elif law == "lag":
        # DC gain 2, high-frequency gain 0.5.
        if previous is not None:
            filt = _clip(LAG_BETA * filt + LAG_GAMMA * (measured - LAG_ALPHA * previous),
                         -STATE_LIMIT, STATE_LIMIT)
        generator_scale = _scale(1.0 - LAG_GAIN * filt)
        critic_scale = _scale(1.0 + LAG_GAIN * filt)
    elif law == "notch":
        # Unity-DC notch at Nyquist. The removed component is the period-2 mode.
        rho = NOTCH_RHO
        gain0 = (1.0 + rho) ** 2 / 4.0
        output = (gain0 * (measured + 2.0 * state["e1"] + state["e2"])
                  - 2.0 * rho * state["y1"] - rho * rho * state["y2"])
        output = _clip(output, -STATE_LIMIT, STATE_LIMIT)
        oscillating = measured - output
        state["e2"], state["e1"] = state["e1"], measured
        state["y2"], state["y1"] = state["y1"], output
        generator_scale = _scale(1.0 - NOTCH_GAIN * oscillating)
        critic_scale = _scale(1.0 + NOTCH_GAIN * oscillating)
    elif law == "reset_integral":
        if previous is not None and measured * previous < 0:
            integral = 0.0
        else:
            integral = _clip(integral + measured, -RESET_INTEGRAL_LIMIT, RESET_INTEGRAL_LIMIT)
        generator_scale = _scale(1.0 - RESET_GAIN * integral)
        critic_scale = _scale(1.0 + RESET_GAIN * integral)
    elif law == "anti_windup":
        if saturated:
            integral *= ANTI_LEAK
            critic_scale = ANTI_SCALE
            generator_scale = 1.0
        else:
            integral = _clip(integral + measured, -ANTI_INTEGRAL_LIMIT, ANTI_INTEGRAL_LIMIT)
            generator_scale = _scale(1.0 - ANTI_GAIN * integral)
            critic_scale = _scale(1.0 + ANTI_GAIN * integral)
    elif law == "cascade":
        slow = CASCADE_BETA * state["e_slow"] + (1.0 - CASCADE_BETA) * measured
        ratio = _clip(1.0 + CASCADE_OUTER * slow, CASCADE_RATIO_MIN, CASCADE_RATIO_MAX)
        balance = state["d_norm"] / (state["g_norm"] + 1e-8)
        critic_scale = _scale(ratio * (1.0 + CASCADE_INNER * (ratio - balance) / (abs(ratio) + 0.1)))
        generator_scale = 1.0
        state["e_slow"] = slow
    elif law == "sliding_boundary":
        surface = _clip(measured / SLIDING_PHI, -1.0, 1.0)
        generator_scale = _scale(1.0 - SLIDING_GAIN * surface)
        critic_scale = _scale(1.0 + SLIDING_GAIN * surface)
    elif law == "event_deadzone":
        active = state["deadzone"]
        magnitude = abs(measured)
        if not active and state["count"] >= DEADZONE_WARMUP and magnitude < DEADZONE_ENTER:
            active = True
        elif active and magnitude > DEADZONE_EXIT:
            active = False
        hold = SCALE_MIN if active else 1.0
        generator_scale = critic_scale = hold
        state["deadzone"] = active
    elif law == "singular_ttur":
        separation = min(1.0, abs(measured))
        critic_scale = _scale(1.0 + TTUR_GAIN * separation)
        generator_scale = _scale(1.0 / (1.0 + TTUR_GAIN * separation))
    else:
        raise ValueError("unknown control law")

    state.update(
        count=state["count"] + 1,
        e_prev=measured,
        rms2=rms2,
        integral=integral,
        deriv=deriv,
        filt_u=filt,
        d_norm=float(d_norm),
        g_norm=float(g_norm),
        saturated=saturated,
        d_scale=float(critic_scale),
        g_scale=float(generator_scale),
        e_hat=float(measured),
    )
    return state, float(generator_scale)


def payoff_gap(fake_logits, real_logits):
    fake, real = fake_logits.detach(), real_logits.detach()
    if fake.shape != real.shape or not fake.numel():
        raise ValueError("control law requires paired nonempty critic logits")
    if not bool(fake.isfinite().all()) or not bool(real.isfinite().all()):
        raise ValueError("control law requires finite critic logits")
    return float(fake.mean() - real.mean())


def gradient_rms(parameters):
    total = 0.0
    count = 0
    for parameter in parameters:
        if parameter.grad is None:
            continue
        grad = parameter.grad.detach()
        if not bool(grad.isfinite().all()):
            raise ValueError("control law requires finite gradients")
        total += float(grad.float().square().sum())
        count += grad.numel()
    return math.sqrt(total / max(count, 1))


def saturated_critic(real_logits, fake_logits, parameters):
    magnitude = 0.5 * (float(real_logits.detach().abs().mean()) + float(fake_logits.detach().abs().mean()))
    return magnitude > ANTI_LOGIT and gradient_rms(parameters) < ANTI_GRAD_RMS


class ControlLaw:
    """Checkpointed controller. Learning-rate edits are restored after the step."""

    def __init__(self, law):
        if law not in LAWS or law == "none":
            raise ValueError("unknown control law")
        self.law = law
        self.packet = initial_packet()
        self.applied_critic = 0
        self.applied_generator = 0
        self._saved = None
        self._pending_saturated = False
        self._pending_d_norm = 0.0

    def critic_scale(self, real_logits, fake_logits, parameters):
        self._pending_d_norm = gradient_rms(parameters)
        magnitude = 0.5 * (float(real_logits.detach().abs().mean())
                           + float(fake_logits.detach().abs().mean()))
        self._pending_saturated = magnitude > ANTI_LOGIT and self._pending_d_norm < ANTI_GRAD_RMS
        if self.law == "anti_windup" and self._pending_saturated:
            return ANTI_SCALE
        return self.packet["d_scale"]

    def generator_scale(self, fake_logits, real_logits, generator_parameters):
        error = payoff_gap(fake_logits, real_logits)
        self.packet, scale = update_command(
            self.law, self.packet, error,
            saturated=self._pending_saturated,
            d_norm=self._pending_d_norm,
            g_norm=gradient_rms(generator_parameters),
        )
        return scale

    def scale_(self, optimizer, scale, skip_ids=()):
        if self._saved is not None:
            raise RuntimeError("control law already holds learning rates")
        saved = [group["lr"] for group in optimizer.param_groups]
        self._saved = (optimizer, saved)
        if scale == 1.0:
            return
        skip = set(skip_ids)
        for group in optimizer.param_groups:
            if skip and any(id(parameter) in skip for parameter in group["params"]):
                continue
            group["lr"] = group["lr"] * scale

    def restore_(self):
        if self._saved is None:
            return
        optimizer, saved = self._saved
        for group, rate in zip(optimizer.param_groups, saved):
            group["lr"] = rate
        self._saved = None

    def state_dict(self):
        return deepcopy({
            "schema": 1,
            "law": self.law,
            "packet": self.packet,
            "applied_critic": self.applied_critic,
            "applied_generator": self.applied_generator,
            "pending_saturated": self._pending_saturated,
        })

    def load_state_dict(self, value):
        if (not isinstance(value, dict) or value.get("schema") != 1 or value.get("law") != self.law
                or set(value) != {"schema", "law", "packet", "applied_critic", "applied_generator",
                                  "pending_saturated"}):
            raise ValueError("control law checkpoint identity mismatch")
        packet = value["packet"]
        if not isinstance(packet, dict) or set(packet) != set(_PACKET_KEYS):
            raise ValueError("invalid control law history schema")
        if type(packet["count"]) is not int or packet["count"] < 0:
            raise ValueError("invalid control law step counter")
        if packet["e_prev"] is not None and (
                type(packet["e_prev"]) not in (int, float) or not math.isfinite(packet["e_prev"])):
            raise ValueError("invalid control law history")
        if type(packet["saturated"]) is not bool or type(packet["deadzone"]) is not bool:
            raise ValueError("invalid control law history flags")
        for key in _PACKET_KEYS:
            if key in ("count", "e_prev", "saturated", "deadzone"):
                continue
            item = packet[key]
            if type(item) not in (int, float) or not math.isfinite(item):
                raise ValueError("invalid control law history")
        if any(packet[key] < 0 for key in ("rms2", "d_norm", "g_norm")):
            raise ValueError("invalid control law RMS history")
        for key in ("applied_critic", "applied_generator"):
            if type(value[key]) is not int or value[key] < 0:
                raise ValueError("invalid control law application counter")
        if type(value["pending_saturated"]) is not bool:
            raise ValueError("invalid control law saturation flag")
        if value["applied_generator"] > packet["count"]:
            raise ValueError("control law applications exceed observed history")
        for key in ("d_scale", "g_scale"):
            if not SCALE_MIN <= packet[key] <= SCALE_MAX:
                raise ValueError("invalid control law scale")
        restored = deepcopy(value)
        self.packet = restored["packet"]
        self.applied_critic = restored["applied_critic"]
        self.applied_generator = restored["applied_generator"]
        self._pending_saturated = restored["pending_saturated"]
        self._saved = None
