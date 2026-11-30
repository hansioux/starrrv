# STAR RRV Hybrid Parliamentary Voting Simulator

Run web-based simulation:
[https://hansioux.github.io/starrrv/starrrv.html](https://hansioux.github.io/starrrv/starrrv.html)

![Simulated STAR + RRV election result](/assets/images/result.png "Simulated STAR + RRV  election result")

## Purpose
Simulate outcomes of STAR voting and Reweighted Range Voting hybrid district plus national party lists voting system and compare that with First Past the Post and MMP.

## Goal
Create a fair, simple and intuitive voting system that encourages multi-party politics and cross party cooperation.  Votes are cast by scoring the candidates and parties based on personal preferences, and would not have to vote only for their second or third preference for tactical voting purposes.  

Options on both tickets will be scored from 0-5 for a unified voting experience.

### STAR Voting for District Seats
STAR (Score Then Automatic Runoff) voting system:
1. Sum up scores for all the candidates.  Two highest scoring candidates are finalists.
2. Elect the finalist scored higher than the other finalist on more ballots. Ballots that score both finalists equally count for neither; if the runoff is tied, the finalist with the higher total score wins.

### Reweighted Range Voting for National Party Lists
This system will allocate seats to maximize total voter satisfaction scores. 

1. Each ballot is given an initial "weight" of 1.
2. The weighted scores on the ballots are summed for each party, thus obtaining that party's total score.
3. The party with the highest total score is awarded a seat. Unlike candidate-based RRV, a party list can win more than one seat, so a party that has already won seats remains eligible. (Note that the first winner in RRV is the same as the winner of a ordinary single-winner Range Voting election using the same ballots.)
4. When a voter "gets her way" in the sense that a party she rated highly wins a seat, her ballot weight should be reduced so that she has less influence on later choices of winners. To accomplish that, each ballot is given a new weight = 1/(1+SUM/MAX), where SUM is the sum of the scores that ballot gives to the winners-so-far (a party's score is counted once for each seat it has won), while MAX is the maximum allowed score (e.g. MAX=99 if allowed scores are in the range 0 to 99).
5. Repeat steps 2-4 until the desired number of winners has been chosen.

## Running the Python Simulator
`starrrv.py` runs the same simulation as the web version from the command line and saves the comparison chart as `result.png`.

The project uses [uv](https://docs.astral.sh/uv/) to manage Python and its dependencies (`pyproject.toml` / `uv.lock`). `uv run` creates the `.venv` environment on first use:

```bash
uv run starrrv.py -v 1000 -p 6 -d 79 -n 39 -m 0.8 -s 0.15 -t 0.02
```

(`requirements.txt` is a conda environment export: `conda create --name starrrv --file requirements.txt`.)

| Argument | Default | Description |
|---|---|---|
| `-o`, `--output` | `./results/` | Folder to save the result chart (`result.png`) in. Created if it does not exist. |
| `-v`, `--voters` | `1000` | Number of voters per district. |
| `-p`, `--parties` | `6` | Number of parties. Party A and Party B are the two major parties; other parties with even indexes (C, E, ...) are in Party A's coalition, and odd indexes (D, F, ...) are in Party B's. |
| `-d`, `--districts` | `79` | Number of district seats. |
| `-n`, `--national` | `39` | Number of national party list seats. |
| `-m`, `--major` | `0.8` | Share of voters who support one of the two major parties in an FPTP election (0-1). |
| `-s`, `--star` | `0.15` | Share of major party voters who would score minor party candidates higher under STAR (0-1). |
| `-t`, `--threshold` | `0.02` | Minimum national share (0-1) a party needs to be eligible for national seats. For RRV this is the party's share of all scores; for the FPTP party list and MMP it is the party's share of list votes. |
| `--save` | off | Save the generated ballots. Not implemented in this version. |

The simulation uses a fixed random seed, so the same arguments always produce the same result.
