# endpoint-noise-sweep

When do you decide the user has finished talking? Wait too little and you cut them off mid-sentence.
Wait too long and every turn feels slow, in every room, forever.

The usual answer is a constant: end the turn after 500 ms of quiet. That constant is chosen in a
quiet room and it means something different in a cafe, where background talk looks like speech and
breaks the count, and in the street, where a passing truck masks half a second of speech and looks
exactly like silence. This measures what that costs, on 10 ms frames with the truth kept alongside.

## Run it

```
200 utterances per room, 10 ms frames. A setting is usable when cut-offs stay under 2% and hangs under 5%.

quiet: fastest usable setting
  fixed-silence fixed-silence hold 300ms                 cut-off   0.0%  hang   0.0%  mean  381ms  p95  680ms
                 setting: fixed-silence hold 300ms
  adaptive-floor adaptive-floor hold 300ms margin 0.60    cut-off   1.5%  hang   0.0%  mean  317ms  p95  470ms
                 setting: adaptive-floor hold 300ms margin 0.60
  hysteresis   hysteresis hold 300ms 0.85/0.75          cut-off   0.0%  hang   0.0%  mean  303ms  p95  300ms
                 setting: hysteresis hold 300ms 0.85/0.75

cafe: fastest usable setting
  fixed-silence no setting met the budgets; best attempt: fixed-silence hold 200ms                 cut-off  20.5%  hang   3.5%  mean  956ms  p95 2200ms
  adaptive-floor adaptive-floor hold 300ms margin 0.40    cut-off   1.5%  hang   0.0%  mean  449ms  p95 1030ms
                 setting: adaptive-floor hold 300ms margin 0.40
  hysteresis   hysteresis hold 500ms 0.85/0.75          cut-off   1.5%  hang   0.0%  mean  635ms  p95 1060ms
                 setting: hysteresis hold 500ms 0.85/0.75

street: fastest usable setting
  fixed-silence no setting met the budgets; best attempt: fixed-silence hold 300ms                 cut-off  20.0%  hang   0.0%  mean  719ms  p95 1810ms
  adaptive-floor adaptive-floor hold 300ms margin 0.20    cut-off   1.0%  hang   1.5%  mean  883ms  p95 2110ms
                 setting: adaptive-floor hold 300ms margin 0.20
  hysteresis   hysteresis hold 900ms 0.85/0.75          cut-off   1.0%  hang   0.5%  mean 1037ms  p95 1800ms
                 setting: hysteresis hold 900ms 0.85/0.75

one setting everywhere: the hysteresis setting that survives the street
  hysteresis hold 900ms 0.85/0.75
    hysteresis hold 900ms 0.85/0.75          cut-off   0.0%  hang   0.0%  mean  943ms  p95 1310ms
    hysteresis hold 900ms 0.85/0.75          cut-off   0.0%  hang   3.0%  mean 1305ms  p95 2420ms
    hysteresis hold 900ms 0.85/0.75          cut-off   1.0%  hang   0.5%  mean 1037ms  p95 1800ms
  the same detector tuned for the quiet room alone would wait 303ms there instead of 943ms

masking bursts run up to 800 ms, so any wait shorter than that reads a masked word as silence and ends the turn early
exit: 0
```

## What it says

**A constant tuned in a quiet room fails in both other rooms, in opposite directions.** In the
cafe, false speech frames keep resetting the silence counter, so the turn never ends: at a 200 ms
hold, 20.5% of cafe turns hang and the rest cost about a second of latency. In the street, masked
speech looks like silence, so a 300 ms hold cuts off 20% of turns. No hold in the sweep satisfies
both budgets in either room.

**Two policies do have a usable setting everywhere.** A noise-floor tracker with a margin, and a
two-threshold hysteresis, both find settings in all three rooms:

| room | adaptive-floor | hysteresis |
| --- | --- | --- |
| quiet | 317 ms at 1.5% cut-offs | 303 ms at 0% cut-offs |
| cafe | 449 ms at 1.5% cut-offs | 635 ms at 1.5% cut-offs |
| street | 883 ms at 1.0% cut-offs | 1037 ms at 1.0% cut-offs |

**The street is expensive for a reason you can name.** Masking bursts run up to 800 ms, so any wait
shorter than that will read a masked word as silence and end the turn early. The quiet room does not
need 900 ms; it gets it anyway if you ship one setting.

| one hysteresis setting (900 ms, 0.85/0.75) | mean latency | cut-offs | hangs |
| --- | --- | --- | --- |
| quiet | 943 ms | 0.0% | 0.0% |
| cafe | 1305 ms | 0.0% | 3.0% |
| street | 1037 ms | 1.0% | 0.5% |

That setting costs the quiet room 640 ms per turn against the 303 ms it would use if it were tuned
alone. That gap is the price of not knowing which room you are in, and closing it needs a signal
this repo does not model: audio energy dropping out versus a speaker actually stopping.

## The policies

| policy | ends the turn when |
| --- | --- |
| `fixed-silence` | N frames below a constant probability |
| `adaptive-floor` | N frames below the tracked noise floor plus a margin |
| `hysteresis` | N frames below a stop threshold, after starting above a higher start threshold |

The floor tracker falls quickly and rises slowly. A tracker that follows the signal upward would
climb on the speech itself and then call the speech silence, which is the failure that makes naive
adaptive detectors worse than fixed ones.

A fourth idea, scaling the wait with the measured floor, was written and removed: it never beat the
plain adaptive version, because the floor says how loud a room is, not how long a masking burst
lasts, and the burst is what sets the wait.

## Library use

```python
from endpoint import Hysteresis, evaluate, generate

data = generate(count=200, seed=30)
policy = Hysteresis(hold_ms=900, high=0.85, low=0.75)
print(evaluate(policy, data["street"]).describe())
```

A policy is anything with a `detect(probability)` method returning the frame index where the turn
ends, or `None`. `evaluate` returns cut-off rate, hang rate, mean and p95 latency, so a real
detector's logged decisions can be scored the same way.

## Tests

```
$ python3 -m unittest discover -s tests -t .
....usage: endpoint-noise-sweep [-h] {bench} ...
endpoint-noise-sweep: error: the following arguments are required: command
................................
----------------------------------------------------------------------
Ran 36 tests in 2.614s

OK
exit: 0
```

36 tests over frame generation and its truth, the noise bursts, the floor tracker's asymmetry, each
policy's threshold semantics, the cut-off, hang and latency accounting, the parameter search, and
the command line.

## What it does not do

- The VAD output is synthetic. Masking and babble are drawn from plausible distributions with
  bursts, not measured from a real detector, so the absolute latencies mean nothing and only the
  comparisons do.
- Pauses inside an utterance are 40 to 260 ms. Real speakers pause for a second while thinking, and
  a pause that long is indistinguishable from the end of a turn by any policy here.
- The truth is per-frame speech activity, not semantics. A turn that ends after a complete sentence
  but before the speaker's trailing "and, uh" is scored as a cut-off.
- Only three environments and three policies. Telephony, echo cancellation and multiple speakers
  are not modelled, and all three of those change the picture.
- No audio. Everything downstream of the detector is a probability sequence, which is the right
  level for this question and useless for debugging a microphone.

## Layout

```
endpoint/data.py      frames, truth, noise floors and bursts per room
endpoint/policies.py  fixed silence, noise-floor tracking, hysteresis
endpoint/evaluate.py  cut-offs, hangs, latency, parameter search
endpoint/cli.py       per-room operating points, then one setting everywhere
```
