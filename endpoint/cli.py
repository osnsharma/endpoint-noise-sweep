"""Command line: what each detector can achieve in each room, and what one setting costs.

The useful comparison is not "which detector is best". It is: in this room, is there any
setting that keeps cut-offs and hangs under budget, and if so what latency does it cost.
Then: if you use one setting everywhere, what does the worst room charge the best one.
"""

import argparse
import sys

from .data import ENVIRONMENTS, generate
from .evaluate import evaluate, tune
from .policies import AdaptiveFloor, FixedSilence, Hysteresis

CUT_OFF_BUDGET = 0.02
HANG_BUDGET = 0.05

POLICY_CLASSES = (FixedSilence, AdaptiveFloor, Hysteresis)

GRIDS = {
    FixedSilence: tuple({"hold_ms": value} for value in (200, 300, 400, 500, 700, 900, 1100, 1300, 1600, 2000)),
    AdaptiveFloor: tuple(
        {"hold_ms": value, "margin": margin}
        for value in (200, 300, 400, 500, 700, 900, 1100, 1300)
        for margin in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6)
    ),
    Hysteresis: tuple(
        {"hold_ms": value, "high": high, "low": low}
        for value in (200, 300, 400, 500, 700, 900, 1100, 1300, 1600, 2000)
        for high, low in ((0.8, 0.6), (0.8, 0.7), (0.9, 0.7), (0.85, 0.75))
    ),
}


def cmd_bench(args):
    data = generate(count=args.utterances, seed=args.seed)
    print(
        "%d utterances per room, 10 ms frames. A setting is usable when cut-offs stay under %.0f%% "
        "and hangs under %.0f%%." % (len(data["quiet"]), CUT_OFF_BUDGET * 100, HANG_BUDGET * 100)
    )
    print("")
    chosen = {}
    for room in ENVIRONMENTS:
        print("%s: fastest usable setting" % room)
        for policy_class in POLICY_CLASSES:
            policy, point = tune(
                policy_class, GRIDS[policy_class], data[room], cut_off_budget=CUT_OFF_BUDGET, hang_budget=HANG_BUDGET
            )
            if policy is None:
                print(
                    "  %-12s no setting met the budgets; best attempt: %s"
                    % (policy_class.name, point.describe())
                )
                continue
            chosen[(room, policy_class)] = policy
            print("  %-12s %s" % (policy_class.name, point.describe()))
            print("  %-12s   setting: %s" % ("", policy.describe()))
        print("")

    street_hysteresis = chosen.get(("street", Hysteresis))
    if street_hysteresis is not None:
        print("one setting everywhere: the hysteresis setting that survives the street")
        print("  %s" % street_hysteresis.describe())
        for room in ENVIRONMENTS:
            point = evaluate(street_hysteresis, data[room])
            print("    " + point.describe())
        quiet_point = evaluate(street_hysteresis, data["quiet"])
        quiet_best = chosen.get(("quiet", Hysteresis))
        if quiet_best is not None:
            best_point = evaluate(quiet_best, data["quiet"])
            print(
                "  the same detector tuned for the quiet room alone would wait %dms there instead of %dms"
                % (round(best_point.mean_latency_ms), round(quiet_point.mean_latency_ms))
            )
    print("")
    print(
        "masking bursts run up to 800 ms, so any wait shorter than that reads a masked word as silence "
        "and ends the turn early"
    )
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="endpoint-noise-sweep",
        description="Compare end-of-turn detectors under quiet, cafe and street noise.",
    )
    subs = parser.add_subparsers(dest="command", required=True)
    bench = subs.add_parser("bench", help="per-room operating points, then one setting everywhere")
    bench.add_argument("--utterances", type=int, default=200)
    bench.add_argument("--seed", type=int, default=30)
    bench.set_defaults(func=cmd_bench)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
