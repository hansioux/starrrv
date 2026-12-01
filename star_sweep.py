#!/usr/bin/env python
# coding: utf-8

# STAR crossover sweep
#
# Runs the STAR district elections from starrrv.py over a range of
# "major voters scoring minor higher" (crossover) values and charts:
#   1. the average score of major vs minor parties, and
#   2. how many districts send which pair of finalists to the runoff,
#      with the number of districts won by major parties.
# This shows why major parties lose district seats over a narrow range of
# crossover values: they stop making the top two in the scoring round.

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

import starrrv

# Chart colors (categorical slots 1-3 of the validated reference palette)
MAJOR_COLOR = '#257de0'   # blue: major parties / Major vs major finals
MINOR_COLOR = '#f47230'   # orange: minor parties / Minor vs minor finals
MIXED_COLOR = '#00b894'   # aqua: Major vs minor finals
TEXT_PRIMARY = '#191919'
TEXT_SECONDARY = '#666666'
GRID_COLOR = '#e5e5e5'

PAIR_TYPES = ['Major vs major', 'Major vs minor', 'Minor vs minor']


def simulate_star_districts(crossover, num_voters, num_parties, num_districts, total_domin_pref, seed=42):
    """ STAR district elections for one crossover value, using the same ballot
    generation as starrrv.py. Returns average party scores and finalist/winner counts. """
    party_names = [f"Party {chr(65+i)}" for i in range(num_parties)]
    dominant = [0, 1]
    majors = [party_names[i] for i in dominant]
    star_pref = (total_domin_pref * crossover) + (1 - total_domin_pref)

    rng = np.random.default_rng(seed=seed)
    ballots = starrrv.generate_star_ballots(num_voters, num_districts, dominant, rng, star_pref, num_parties)

    pair_counts = dict.fromkeys(PAIR_TYPES, 0)
    major_wins = 0
    for i in range(num_districts):
        district_df = pd.DataFrame(ballots[i * num_voters:(i + 1) * num_voters], columns=party_names)
        result = starrrv.star_voting_result(district_df)
        majors_in_final = sum(f in majors for f in result['finalists'])
        pair_counts[PAIR_TYPES[2 - majors_in_final]] += 1
        major_wins += result['winner'] in majors

    averages = pd.Series(ballots.mean(axis=0), index=party_names)
    return {
        'major_avg': averages[majors].mean(),
        'minor_avg': averages.drop(majors).mean(),
        **pair_counts,
        'major_wins': major_wins,
    }


def crossing_point(x, diff):
    """ Linearly interpolate the first x where diff changes sign from positive to non-positive. """
    for i in range(1, len(x)):
        if diff[i - 1] > 0 >= diff[i]:
            return x[i - 1] + (x[i] - x[i - 1]) * diff[i - 1] / (diff[i - 1] - diff[i])
    return None


def style_axis(ax):
    ax.grid(axis='y', color=GRID_COLOR, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    for side in ('left', 'bottom'):
        ax.spines[side].set_color('#bbbbbb')
    ax.tick_params(colors=TEXT_SECONDARY)


def plot_sweep(sweep, compare, args, out_file):
    x = sweep.index.values * 100
    cross = crossing_point(x, (sweep['major_avg'] - sweep['minor_avg']).values)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 9), sharex=True,
                                   gridspec_kw={'height_ratios': [1, 1.3]})

    # Panel 1: average score per voter, major vs minor parties
    ax1.plot(x, sweep['major_avg'], color=MAJOR_COLOR, linewidth=2, label='Major parties (A, B)')
    ax1.plot(x, sweep['minor_avg'], color=MINOR_COLOR, linewidth=2, label='Minor parties (each)')
    ax1.text(x[-1] + 0.2, sweep['major_avg'].iloc[-1], 'Major', color=TEXT_PRIMARY, va='center')
    ax1.text(x[-1] + 0.2, sweep['minor_avg'].iloc[-1], 'Minor', color=TEXT_PRIMARY, va='center')
    ax1.set_ylabel('Average score per voter (0-5)', color=TEXT_PRIMARY)
    ax1.set_title('Scoring round: average score of each party', loc='left', color=TEXT_PRIMARY)
    ax1.legend(loc='upper center', frameon=False, ncol=2)
    style_axis(ax1)

    # Panel 2: districts by finalist pair, plus major-party district wins
    ax2.stackplot(x, [sweep[p] for p in PAIR_TYPES], labels=[f"Finalists: {p}" for p in PAIR_TYPES],
                  colors=[MAJOR_COLOR, MIXED_COLOR, MINOR_COLOR], alpha=0.85,
                  edgecolor='white', linewidth=2)
    ax2.plot(x, sweep['major_wins'], color=TEXT_PRIMARY, linewidth=2,
             label=f"Districts won by major parties ({args.voters:,} voters/district)")
    ax2.plot(x, compare['major_wins'], color=TEXT_PRIMARY, linewidth=2, linestyle=(0, (4, 3)),
             label=f"Districts won by major parties ({args.compare_voters:,} voters/district)")
    ax2.set_ylim(0, args.districts)
    ax2.set_ylabel('Districts', color=TEXT_PRIMARY)
    ax2.set_xlabel('Major party voters scoring minor parties higher (%)', color=TEXT_PRIMARY)
    ax2.set_title('Runoff: which parties reach it, and who wins', loc='left', color=TEXT_PRIMARY)
    ax2.legend(loc='upper center', bbox_to_anchor=(0.5, -0.14), frameon=False, ncol=2)
    style_axis(ax2)

    if cross is not None:
        for ax in (ax1, ax2):
            ax.axvline(cross, color=TEXT_SECONDARY, linewidth=1, linestyle=(0, (2, 2)))
        ax1.annotate(f"Average scores cross at {cross:.1f}%", xy=(cross, ax1.get_ylim()[0]),
                     xytext=(6, 8), textcoords='offset points', color=TEXT_SECONDARY)

    ax2.set_xlim(x[0], x[-1])
    fig.suptitle(f"STAR district results across crossover values\n"
                 f"{args.voters:,} voters per district; {args.districts} districts; "
                 f"{args.major*100:.0f}% total support for major parties",
                 fontsize=13, color=TEXT_PRIMARY)
    fig.tight_layout(rect=[0, 0, 0.97, 1])
    os.makedirs(os.path.dirname(out_file) or '.', exist_ok=True)
    fig.savefig(out_file, dpi=100)
    plt.close(fig)


def main(args):
    crossovers = np.round(np.arange(args.min, args.max + args.step / 2, args.step), 4)
    sweep, compare = [], []
    for c in crossovers:
        sweep.append(simulate_star_districts(c, args.voters, args.parties, args.districts, args.major))
        compare.append(simulate_star_districts(c, args.compare_voters, args.parties, args.districts, args.major))
        print(f"{c*100:5.1f}%: major districts won {sweep[-1]['major_wins']:2d}/{args.districts} "
              f"({args.compare_voters} voters: {compare[-1]['major_wins']:2d})")
    sweep = pd.DataFrame(sweep, index=crossovers)
    compare = pd.DataFrame(compare, index=crossovers)

    out_file = os.path.join(args.output, 'star_sweep.png')
    plot_sweep(sweep, compare, args, out_file)
    print(f"\nChart saved to '{out_file}'")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Chart STAR district results across a range of crossover values.")
    parser.add_argument('-o', '--output', type=str, default='./results/', help='Path for output folder.')
    parser.add_argument('-v', '--voters', type=int, default=10000, help="Number of voters PER DISTRICT.")
    parser.add_argument('-c', '--compare-voters', type=int, default=1000, help="Voters per district for the comparison line.")
    parser.add_argument('-p', '--parties', type=int, default=6, help="Number of parties.")
    parser.add_argument('-d', '--districts', type=int, default=79, help="Number of district seats.")
    parser.add_argument('-m', '--major', type=float, default=0.7, help="Ratio of voters for both major parties in a FPTP election.")
    parser.add_argument('--min', type=float, default=0.35, help="Lowest crossover value.")
    parser.add_argument('--max', type=float, default=0.50, help="Highest crossover value.")
    parser.add_argument('--step', type=float, default=0.005, help="Crossover step.")
    args = parser.parse_args()

    main(args)
