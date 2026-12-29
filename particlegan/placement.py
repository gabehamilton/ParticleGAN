"""Recipe-owned seen-data placement target table (opt-in ``Recipe.placement_weight``).

Every generator phase the trainer hands this object the update's seen real rows
(critic and generator batches) and the current clean outputs ``G(c_k)`` of the
first ``rows`` prior rows (MoG: component means). The object

1. stores the seen rows in a FIFO memory (``memory`` rows) and in one adaptive
   histogram per fixed projection direction (all seen data; the range doubles
   when data leave it, so no data scale is declared);
2. moves a free target table ``T`` (one row per placed prior row, initialised
   from the outputs at activation) by ``inner_steps`` rounds of
   (a) sliced midpoint-quantile matching: on every direction an atom of rank
       r moves to the all-seen quantile at level (r + .5) / n, averaged over
       directions and scaled by the output dimension, times ``sliced_step``;
   (b) outputs of dimension >= 2 only: a local radial quantile step. Anchors
       drawn from the memory by the placement stream are moved to local data
       means by flat-kernel mean shift (``shifts`` iterations, ball radius =
       ``radial_scale`` x Scott bandwidth of the memory; all but the last
       iteration use a memory subsample of stride ``max(1, count // shift_rows)``,
       the last one the whole memory). Inside each ball the
       atoms, ranked by distance to the anchor, move along their rays to the
       in-ball data's midpoint distance quantiles (``radial_step``). With ``centred``
       (``Recipe.placement_radial_centred``) every radial distance is taken on rows centred at
       the quantized seen-data origin ``o = s * round(m / s)`` per coordinate (``_origin``); the
       anchors are moved back by ``o`` before the table distances. Off (default): the v1 step.
3. returns ``T``. The trainer's term is ``weight * mean_k |G(c_k) - T_k|^2 / s^2``
   (``s^2`` = per-coordinate variance of the memory). With ``placement_lr == 0`` it
   joins the base generator loss; otherwise, after the base generator step, its own
   annealed Adam takes ``placement_fit_steps`` iterations on it (G and prior codes).

With ``gap_levels`` (``Recipe.placement_gap_levels``; one dimension only) the levels of step (a) are split at
the gaps of the all-seen histogram: every separated segment gets whole rows and its own midpoint levels
(``_gap_levels``). Off (default), in higher dimensions and without a gap: (r + .5) / n.

No labels, target law, mode count or task scale enters. In one dimension the
single-direction sliced step is already exact midpoint-quantile placement, so
step (b) is declared inactive there (folding about a centre would lose sign).
State (memory, histograms, table, moments, anchor stream, update counter) is checkpointed.
Schema 2 (placement revision r2) adds the update counter; schema-1 packets are refused.
Schema 3 = schema 2 + the stored gap-level allocation, used exactly when ``gap_levels`` is on.
"""
import math

import torch

SCHEMA = 2  # r2: the packet records the number of table updates; schema 1 is refused
GAP_SCHEMA = 3  # gap_levels tables: schema 2 + the rows per segment


def _frame(dim, count, dtype):
    """Fixed unit directions (dim, L): 1-D identity, 2-D evenly spaced angles, else a trig frame."""
    if dim == 1:
        return torch.ones(1, 1, dtype=dtype)
    if dim == 2:
        angles = (torch.arange(count, dtype=dtype) + .5) * (math.pi / count)
        return torch.stack((angles.cos(), angles.sin()))
    coords = torch.arange(1, dim + 1, dtype=dtype)[:, None]
    index = torch.arange(1, count + 1, dtype=dtype)[None, :]
    frame = torch.sin(coords * index * math.sqrt(2)) + torch.cos(coords * index * math.sqrt(3))
    return frame / frame.norm(dim=0, keepdim=True)


def _hist_quantile(counts, lo, width, levels):
    """Midpoint quantiles of row-wise histograms (K, B) at levels (K, n), linear inside bins."""
    cdf = counts.cumsum(1)
    total = cdf[:, -1:].clamp_min(1)
    cdf = cdf / total
    bins = counts.shape[1]
    j = torch.searchsorted(cdf, levels.contiguous()).clamp(max=bins - 1)
    hi = torch.gather(cdf, 1, j)
    lo_c = torch.where(j > 0, torch.gather(cdf, 1, (j - 1).clamp(min=0)), torch.zeros_like(hi))
    frac = ((levels - lo_c) / (hi - lo_c).clamp_min(1e-15)).clamp(0, 1)
    return lo[:, None] + width[:, None] * (j.to(levels.dtype) + frac)


class PlacementTable:
    """Checkpointed placement state; see the module docstring."""

    def __init__(self, *, rows, memory, directions, bins, inner_steps, sliced_step, radial_step,
                 anchors, radial_scale, shifts, shift_rows, generator, centred=False,
                 gap_levels=False):
        if not isinstance(generator, torch.Generator) or generator.device.type != "cpu":
            raise ValueError("the placement stream must be a CPU torch.Generator")
        self.rows, self.capacity, self.directions, self.bins = rows, memory, directions, bins
        self.inner_steps, self.sliced_step, self.radial_step = inner_steps, sliced_step, radial_step
        self.anchors, self.radial_scale, self.shifts, self.shift_rows = anchors, radial_scale, shifts, shift_rows
        if type(centred) is not bool:
            raise ValueError("centred must be a boolean")
        self.generator, self.centred, self.gap_levels = generator, centred, gap_levels
        self.schema = GAP_SCHEMA if gap_levels else SCHEMA
        self.allocation = None     # gap_levels: int64 rows per segment, left to right
        self.updates = 0           # completed table updates (one per trainer update)
        self.table = None          # (rows, dim) float64 target table
        self.memory = None         # (capacity, dim) float32 FIFO of seen rows
        self.count = self.cursor = 0
        self.frame = self.lo = self.width = self.hist = None
        self.moments = None        # float64 [n, sum (dim), sum of squares (dim)]
        self.last_residual = float("nan")
        self.last_anchors_used = 0  # telemetry: anchors that moved rows in the last radial pass

    # ---------------------------------------------------------------- data
    def _start(self, data, current):
        dim = current.shape[1]
        self.table = current.detach().to("cpu", torch.float64).clone()
        self.allocation = torch.tensor([len(self.table)])
        self.memory = torch.zeros(self.capacity, dim, dtype=torch.float32)
        count = 1 if dim == 1 else self.directions
        self.frame = _frame(dim, count, torch.float64)
        proj = data @ self.frame
        span = (proj.max(0).values - proj.min(0).values).clamp_min(1e-12)
        self.lo = proj.min(0).values - span / 2
        self.width = 2 * span / self.bins
        self.hist = torch.zeros(count, self.bins, dtype=torch.float64)
        self.moments = torch.zeros(1 + 2 * dim, dtype=torch.float64)

    def _expand(self, proj):
        """Double the range (merge bin pairs, pad a quarter each side) until every projection fits."""
        while True:
            top = self.lo + self.width * self.bins
            bad = ((proj < self.lo) | (proj >= top)).any(0)
            if not bad.any():
                return
            for k in torch.nonzero(bad).flatten().tolist():
                merged = self.hist[k].view(-1, 2).sum(1)
                pad = self.bins // 4
                self.hist[k] = torch.cat((merged.new_zeros(pad), merged, merged.new_zeros(pad)))
                self.lo[k] = self.lo[k] - self.width[k] * self.bins / 2
                self.width[k] = self.width[k] * 2

    def _push(self, data):
        n, dim = data.shape
        proj = data @ self.frame
        self._expand(proj)
        idx = ((proj - self.lo) / self.width).floor().long().clamp(0, self.bins - 1)
        self.hist.scatter_add_(1, idx.T.contiguous(), torch.ones(proj.shape[1], n, dtype=torch.float64))
        self.moments += torch.cat((data.new_tensor([n]), data.sum(0), data.square().sum(0)))
        for chunk in torch.split(data.to(torch.float32), self.capacity):
            k = len(chunk)
            slots = (self.cursor + torch.arange(k)) % self.capacity
            self.memory[slots] = chunk
            self.cursor = (self.cursor + k) % self.capacity
            self.count = min(self.capacity, self.count + k)

    def variance(self):
        """Mean per-coordinate variance of all seen rows (the loss scale)."""
        dim = self.table.shape[1]
        n = self.moments[0].clamp_min(1)
        mean = self.moments[1:1 + dim] / n
        return float((self.moments[1 + dim:] / n - mean.square()).mean().clamp_min(1e-12))

    def _origin(self):
        """Quantized seen-data origin ``s * round(m / s)`` per coordinate (float64, (dim,)); zero when
        every ``|m_j| < s / 2``. A pure function of the checkpointed moments."""
        dim = self.table.shape[1]
        mean = self.moments[1:1 + dim] / self.moments[0].clamp_min(1)
        s = math.sqrt(self.variance())
        return s * torch.round(mean / s)

    # ---------------------------------------------------------------- table moves
    def _segments(self):
        """Seen-row counts (0, cuts, N) at the segment edges. A stretch is a run of the axis with less than
        half a table row of mass, longer than .1 seen sd; overlapping stretches give one cut, at the longest
        empty interval of the longest one, kept if both sides of it hold at least 8 table rows of mass."""
        bins = self.hist[0].nonzero().flatten()                          # occupied bins only
        count = self.hist[0, bins]
        seen = count.cumsum(0)
        total = seen[-1]
        half = math.ceil(.5 * float(total) / len(self.table))
        far = torch.searchsorted(bins.double(), bins + .1 * math.sqrt(self.variance()) / self.width[0], right=True)
        before = torch.cat((seen - count, torch.full((1,), math.inf, dtype=torch.float64)))
        first = torch.maximum(before[:-1], before[far] - half)           # first row of the bin that starts a stretch
        starts = (first < seen).nonzero().flatten()
        reach = torch.searchsorted(seen, seen + half).clamp(max=len(bins) - 1)
        span, cuts = bins[reach] - bins, []
        apart = (first[starts[1:]] - seen[starts[:-1]] >= half).nonzero().flatten() + 1
        for group in torch.tensor_split(starts, apart) if len(starts) else ():
            s = group[span[group].argmax()]
            left = seen[s + bins[s:reach[s] + 1].diff().argmax()]
            if min(left, total - left) * len(self.table) >= 8 * total:
                cuts.append(left)
        return torch.stack((torch.zeros_like(total), *cuts, total))

    def _gap_levels(self):
        """Level of every rank, or None without a gap. The allocation is kept until the number of segments
        changes or a segment's mass is a full row off; then largest remainder, at least one row each."""
        edges, n = self._segments(), len(self.table)
        total = edges[-1]
        mass = edges.diff() * n                                          # in rows * total: exact integers
        if len(mass) != len(self.allocation) or bool(((mass - self.allocation * total).abs() >= total).any()):
            rows = (mass / total).floor().clamp_min(1)
            rest = (mass - rows * total).argsort(descending=True, stable=True)
            rows[rest[:max(0, n - int(rows.sum()))]] += 1
            while rows.sum() > n:                                        # single-row floors overdrew the total
                rows[rows.argmax()] -= 1
            self.allocation = rows.long()
        if len(mass) == 1:
            return None
        edges = edges / total
        return torch.cat([a + (torch.arange(k, dtype=torch.float64) + .5) / k * (b - a)
                          for k, a, b in zip(self.allocation.tolist(), edges[:-1], edges[1:])])

    def _sliced(self):
        T = self.table
        proj = T @ self.frame                                            # (n, L)
        rank = proj.argsort(0).argsort(0)
        levels = self._gap_levels() if self.gap_levels and T.shape[1] == 1 else None
        levels = (rank.to(torch.float64) + .5) / len(T) if levels is None else levels[rank]
        q = _hist_quantile(self.hist, self.lo, self.width, levels.T)
        disp = q.T - proj
        self.table = T + self.sliced_step * T.shape[1] * (disp @ self.frame.T) / self.frame.shape[1]

    def _radial(self):
        T = self.table
        dim = T.shape[1]
        Y = self.memory[:self.count]
        shift = False
        if self.centred:
            o32 = self._origin().to(torch.float32)
            shift = bool(o32.any())
            if shift:  # radial distances on centred rows; the anchors return by o below
                Y = Y - o32
        scott = math.sqrt(self.variance()) * self.count ** (-1.0 / (dim + 4))
        rho = self.radial_scale * scott
        seeds = torch.randint(self.count, (self.anchors,), generator=self.generator)
        c = Y[seeds].clone()
        y_sq = Y.square().sum(1)
        stride = max(1, self.count // self.shift_rows)
        Ys, ys_sq = Y[::stride], y_sq[::stride]
        for step in range(self.shifts):
            # All but the last mean-shift iteration use the strided subsample; the
            # last one takes the in-ball mean of the whole memory.
            Yi, yi_sq = (Y, y_sq) if step == self.shifts - 1 else (Ys, ys_sq)
            d2 = c.square().sum(1, keepdim=True) + yi_sq[None] - 2 * c @ Yi.T
            inb = (d2 < rho * rho).to(Y.dtype)
            c = inb @ Yi / inb.sum(1, keepdim=True).clamp_min(1)
        d2 = (c.square().sum(1, keepdim=True) + y_sq[None] - 2 * c @ Y.T).clamp_min(0)
        idx = (d2.sqrt() * (self.bins / rho)).floor().long().clamp(max=self.bins)
        offs = torch.arange(self.anchors)[:, None] * (self.bins + 1)
        hist = torch.bincount((idx + offs).flatten(), minlength=self.anchors * (self.bins + 1))
        hist = hist.view(self.anchors, self.bins + 1)[:, :-1].to(torch.float64)
        c64 = c.to(torch.float64)
        if shift:
            c64 = c64 + o32.double()
        dX = torch.cdist(c64, T)                                          # (A, n)
        disp = torch.zeros_like(T)
        cnt = torch.zeros(len(T), dtype=torch.float64)
        width = torch.full((1,), rho / self.bins, dtype=torch.float64)
        zero = torch.zeros(1, dtype=torch.float64)
        used = 0
        for a in range(self.anchors):
            sel = torch.nonzero(dX[a] < rho).flatten()
            if len(sel) == 0 or hist[a].sum() < len(sel):
                continue
            used += 1
            dx = dX[a, sel]
            lev = (dx.argsort().argsort().to(torch.float64) + .5) / len(sel)
            q = _hist_quantile(hist[a:a + 1], zero, width, lev[None])[0]
            ray = (T[sel] - c64[a]) / dx.clamp_min(1e-12)[:, None]
            disp[sel] += (q - dx)[:, None] * ray
            cnt[sel] += 1
        has = cnt > 0
        T = T.clone()
        T[has] += self.radial_step * disp[has] / cnt[has, None]
        self.table = T
        self.last_anchors_used = used

    @property
    def wrapped(self):
        """True once more rows were seen than the FIFO holds (the radial step then sees a window)."""
        return self.moments is not None and int(self.moments[0]) > self.capacity

    @torch.no_grad()
    def update(self, batches, current):
        """Push this update's seen rows, move the table and return it on ``current``'s device/dtype."""
        data = torch.cat([b.detach().flatten(1).to("cpu", torch.float64) for b in batches])
        if self.table is None:
            self._start(data, current.flatten(1))
        if current.flatten(1).shape != self.table.shape:
            raise ValueError("placement rows/dimension changed after activation")
        self._push(data)
        self.last_anchors_used = 0
        for _ in range(self.inner_steps):
            if self.sliced_step:
                self._sliced()
            if self.radial_step and self.table.shape[1] >= 2:
                self._radial()
        self.updates += 1
        out = self.table.to(device=current.device, dtype=current.dtype)
        self.last_residual = float((current.detach().flatten(1) - out).square().sum(1).mean().sqrt())
        return out.view_as(current)

    # ---------------------------------------------------------------- checkpoint
    def state_dict(self):
        active = self.table is not None
        return {"schema": self.schema, "generator": self.generator.get_state(),
                "count": self.count, "cursor": self.cursor, "updates": self.updates,
                **({"table": self.table.clone(), "memory": self.memory[:self.count].clone(),
                    "frame": self.frame.clone(), "lo": self.lo.clone(), "width": self.width.clone(),
                    "hist": self.hist.clone(), "moments": self.moments.clone(),
                    **({"allocation": self.allocation.clone()} if self.gap_levels else {})} if active else {})}

    def check_state(self, state, *, rows=None, updates=None):
        """Validate a checkpoint without mutating; ``rows`` is the trainer's placed row count and
        ``updates`` its completed update count (the packet must come from that update)."""
        if isinstance(state, dict) and state.get("schema") == 1:
            raise ValueError("placement checkpoint schema 1 predates the update counter; incompatible")
        keys = {"schema", "generator", "count", "cursor", "updates"}
        full = keys | {"table", "memory", "frame", "lo", "width", "hist", "moments"} | (
            {"allocation"} if self.gap_levels else set())
        if not isinstance(state, dict) or set(state) not in (keys, full) or state["schema"] != self.schema:
            raise ValueError("invalid placement checkpoint state")
        if type(state["updates"]) is not int or state["updates"] < 0 or (set(state) == full) != (state["updates"] > 0):
            raise ValueError("invalid placement update counter")
        if updates is not None and state["updates"] != updates:
            raise ValueError("placement table packet is from another update")
        count, cursor = state["count"], state["cursor"]
        if type(count) is not int or type(cursor) is not int or not 0 <= cursor < max(1, self.capacity) \
                or not 0 <= count <= self.capacity or (count < self.capacity and cursor != count):
            raise ValueError("invalid placement memory cursor")
        if not isinstance(state["generator"], torch.Tensor):
            raise ValueError("invalid placement stream state")
        torch.Generator().set_state(state["generator"])
        if set(state) != full:
            if count or cursor:
                raise ValueError("inactive placement checkpoint cannot hold seen rows")
            return
        if not all(isinstance(state[k], torch.Tensor) for k in full - keys):
            raise ValueError("invalid placement checkpoint tensors")
        T = state["table"]
        dim = T.shape[1] if T.ndim == 2 else 0
        lines = 1 if dim == 1 else self.directions
        shapes = {"table": (len(T), dim), "memory": (count, dim), "frame": (dim, lines), "lo": (lines,),
                  "width": (lines,), "hist": (lines, self.bins), "moments": (1 + 2 * dim,)}
        if (T.ndim != 2 or dim < 1 or (rows is not None and len(T) != rows)
                or any(tuple(state[k].shape) != shape for k, shape in shapes.items())
                or any(state[k].dtype != (torch.float32 if k == "memory" else torch.float64) for k in shapes)
                or not all(torch.isfinite(state[k]).all() for k in shapes)
                or bool((state["width"] <= 0).any()) or int(state["moments"][0]) < count):
            raise ValueError("invalid placement checkpoint tensors")
        if self.gap_levels and (state["allocation"].dtype != torch.int64 or state["allocation"].ndim != 1
                                or bool((state["allocation"] < 1).any()) or int(state["allocation"].sum()) != len(T)):
            raise ValueError("invalid placement allocation")

    def load_state_dict(self, state):
        self.check_state(state)
        self.generator.set_state(state["generator"])
        self.count, self.cursor, self.updates = state["count"], state["cursor"], state["updates"]
        if "table" not in state:
            self.table = self.memory = self.frame = self.lo = self.width = self.hist = self.moments = None
            return
        self.table = state["table"].clone()
        self.memory = torch.zeros(self.capacity, self.table.shape[1], dtype=torch.float32)
        self.memory[:len(state["memory"])] = state["memory"]
        for key in ("frame", "lo", "width", "hist", "moments") + (("allocation",) if self.gap_levels else ()):
            setattr(self, key, state[key].clone())
