#!/bin/zsh
# v8.sh replay | rehearse | dev X --parent P | practice X A|B | commit X | holdout N | page | test      (tail -f v8/v8.log)
O=${0:A:h:h}
: ${V8_WORKTREE:="$O/../../work/wt-v8"}   # two steps: zsh corrupts "-" in ${${X:-a-b}:A}
export UV_OFFLINE=1 V8_WORKTREE=${V8_WORKTREE:A}
script=bench.py
[[ $1 == test ]] && { script=test_bench.py; shift }
PYC=$(sed -E "s#/[^ ]*/wt-candidate-v6#$V8_WORKTREE#g" $O/v6/py.txt)
exec ${=PYC} $O/v8/$script "$@"
