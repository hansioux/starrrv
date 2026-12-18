# STAR RRV Hybrid Parliamentary Voting Simulator

**English** | [正體中文](README.zh-TW.md)

Run web-based simulation:
[https://hansioux.github.io/starrrv/starrrv.html](https://hansioux.github.io/starrrv/starrrv.html)

Run the Taiwan Legislative Yuan, presidential, mayor and council simulations:
[https://hansioux.github.io/starrrv/starrrv_taiwan.html](https://hansioux.github.io/starrrv/starrrv_taiwan.html)

![Simulated election results for six voting systems, 40% of major party voters scoring minor parties higher](/assets/images/result.png "Simulated election results for six voting systems: 40% of major party voters score minor parties higher")

![Simulated election results for six voting systems, 42% of major party voters scoring minor parties higher](/assets/images/result_42.png "Simulated election results for six voting systems: 42% of major party voters score minor parties higher")

### What the charts show
Both charts use 10,000 voters per district, 6 parties, 79 district seats, 39 national party list seats, 70% total support for the major parties and a 5% national seat threshold. The only difference is the share of major party voters who score minor party candidates higher than their major party in STAR: 40% in the first chart and 42% (the default) in the second.

Minor party seats under each system:

| Major party voters scoring minor parties higher | STAR + RRV | STAR + Closed-List PR | STAR + Equal-Split Approval or Cumulative Voting | FPTP + Party List | MMP |
|---|---|---|---|---|---|
| 40% | 9 (1 district, 8 national) | 13 (1 district, 12 national) | 24 (1 district, 23 national) | 12 | 36 |
| 42% | 35 (26 district, 9 national) | 38 (26 district, 12 national) | 49 (26 district, 23 national) | 12 | 36 |
| 45% (no chart) | 90 (79 district, 11 national) | 91 (79 district, 12 national) | 103 (79 district, 24 national) | 12 | 36 |

If enough people are willing to score small parties ahead of the major parties, the number of minor party seats under STAR + RRV greatly increases compared to FPTP and MMP. Below that tipping point, the major parties still win almost every district and minor parties do slightly worse than under the other two systems. As it is crossed, minor party candidates start winning district seats, which FPTP and MMP rarely give them: at 42%, minor parties already win about as many seats as under MMP and nearly three times as many as under FPTP + Party List, and by 45% they win most of the parliament. FPTP and MMP do not respond to this change at all, because those voters still cast their single vote for a major party.

The four STAR systems share the same district seats and differ only in the 39 national list seats. Closed-list PR keeps the one-party vote of FPTP + Party List, so minor parties win the same 12 list seats at every crossover level. Equal-split approval and cumulative voting give minor parties about twice that, 23 or 24 seats, because crossover voters give all their points to the minor parties of their coalition. In this model the two give the same seats.

#### Major party breakdown point
The two major parties together lose their majority (fewer than 60 of the 118 seats) at about these crossover levels, found by running every 0.1% between 42% and 43%:

| System | Major parties lose their majority at | Districts minor parties need |
|---|---|---|
| STAR + Equal-Split Approval or Cumulative Voting | 42.2% | about 35 |
| STAR + Closed-List PR | 42.5% | about 47 |
| STAR + RRV | 42.6% | about 49 |
| FPTP + Party List | never (major parties keep 106 seats) | |
| MMP | never (major parties keep about 83 seats) | |

The STAR systems break down within half a point of each other, because district seats swing so fast there: minor parties win 28 districts at 42.1% and 47 at 42.5%, and take a majority of the districts at 42.4%. The party list sets the exact point: equal-split approval and cumulative voting give minor parties about 24 list seats, so they need fewer districts than under closed-list PR (12 list seats) or RRV (about 10). Each crossover level is one seeded run, so district counts can wobble by a few seats from one 0.1% step to the next.

Raising the threshold from 2% to 5% changes no seats in any of these runs. With 6 parties, each minor party has about 7.5% of the list vote (30% shared by four parties) and at least that share of the scores and points, so all of them clear 5%. The threshold matters only when minor party support is split among more parties, so that some fall below it.

The speed of the change is exaggerated by the simulation: every district has nearly the same mix of voters, so all districts cross the tipping point within a narrow range (between about 40% and 45% here). In a real election, districts would cross it more gradually as support for small parties grows.

### Why the change is so steep
![STAR district results across crossover values from 35% to 50%](/assets/images/star_sweep.png "STAR district results across crossover values")

The change happens in STAR's scoring round, not in the runoff. Each voter who switches to a minor party's coalition lowers their major party's score from 5 to 1 and raises each of that coalition's minor parties from about 0.5 to about 4. As the crossover share grows, the average scores of the major and minor parties move toward each other and cross at about 42.8% (top panel). Below that point, the two major parties are almost always the two finalists, so a major party wins the district. Above it, minor parties take one or both finalist places (bottom panel), and a minor party usually wins the runoff. Minor party candidates could already beat their own coalition's major party head-to-head well below that point; they just could not reach the runoff.

The dashed line shows the same sweep with 1,000 voters per district instead of 10,000. With fewer voters, random differences between districts are larger, so districts cross the tipping point over a much wider range.

In the [web simulator](https://hansioux.github.io/starrrv/starrrv.html), the **STAR District Results** section shows this for a single run: a tile for every district, colored by which parties reached the runoff, and a step-by-step view of the selected district's scoring round and runoff.

## Purpose
Simulate outcomes of STAR voting and Reweighted Range Voting hybrid district plus national party lists voting system and compare that with First Past the Post and MMP.

The [web simulator](https://hansioux.github.io/starrrv/starrrv.html) also pairs STAR districts with three other national party list systems, described below: closed-list PR, equal-split approval and cumulative voting, all with Sainte-Laguë. Closed-list PR uses the same one-party vote as FPTP + Party List, since a vote for a small party is wasted if it misses the threshold. Equal-split approval and cumulative voting use the same ballots as RRV, giving 12 points to the parties each ballot scores 3 or more. The Python simulator (`starrrv.py`) runs all six systems too.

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


### Closed-List Proportional Representation (Closed-List PR) with Sainte-Laguë for National Party List seats
Closed-list PR is the party list ballot Taiwan uses today: each voter picks one party, and each party ranks its own candidates before the election. Voters cannot change that order. It is used for all seats in Spain, Portugal, Israel, South Africa and others, and for the list seats of mixed systems such as Taiwan's, Japan's and South Korea's. Sainte-Laguë, or a modified form of it, shares out the seats in Germany, New Zealand, Sweden and Norway.

1. Each ballot is one vote for one party.
2. Parties at or over the national seat threshold share the seats in proportion to their votes, by the Sainte-Laguë method: each party's votes are divided by 1, 3, 5, 7, … and the seats go one at a time to the largest of these quotients.
3. Each party's seats go to the candidates at the top of its list, in the order the party set.

Example: 10 seats, and 1,020 votes for parties A (480), B (330), C (140) and D (70). The 10 largest quotients, in the order they win a seat:

| Divided by | A | B | C | D |
|---|---|---|---|---|
| 1 | **480** (1) | **330** (2) | **140** (4) | **70** (7) |
| 3 | **160** (3) | **110** (5) | 46.7 | 23.3 |
| 5 | **96** (6) | **66** (9) | 28 | 14 |
| 7 | **68.6** (8) | 47.1 | 20 | 10 |
| 9 | **53.3** (10) | 36.7 | 15.6 | 7.8 |
| **Seats** | **5** | **3** | **1** | **1** |

The more seats a party already has, the more votes its next seat costs, so seats follow the vote closely. Sainte-Laguë treats large and small parties evenly: the D'Hondt method, which divides by 1, 2, 3, 4, …, favors large parties and would give A 5, B 4, C 1 and D none. Taiwan's largest remainder method (Hare quota) gives the same result as Sainte-Laguë here.

Why it matters: the party vote is simple, and seats follow each party's support closely, small parties over the threshold included. But voters choose only a party: the party's leaders decide who fills its seats, and a voter who likes two parties has to pick one.


### Equal-Split Approval for National Party List seats
Each voter has a fixed number of points and checks every party they support, not just one. The points are shared equally among the parties checked.

1. Each ballot has 12 points. 12 divides evenly among 1, 2, 3, 4 or 6 parties, so most ballots give each party a whole number of points. Any fixed number gives the same seats, since only each party's share counts.
2. A ballot that checks one party gives it all 12 points; two parties get 6 each, three parties 4 each, four parties 3 each, and so on.
3. Parties at or over the national seat threshold (their share of all points) share the seats in proportion to their points by the Sainte-Laguë method, as in closed-list PR.

Example: 8 seats and 100 voters.

| Voters | Check | A | B | C |
|---|---|---|---|---|
| 50 | A | 600 | | |
| 20 | B | | 240 | |
| 20 | A and C | 120 | | 120 |
| 10 | B and C | | 60 | 60 |
| **Points** | | **720** | **300** | **180** |
| **Seats** | | **5** | **2** | **1** |

Under closed-list PR, the 30 voters who also like C would each have to pick one party; if they stayed with A and B, C would win nothing though 30% of voters support it.

Why it matters: voters can support a small party without abandoning a larger one. But each extra party a voter checks takes points from the others they checked, and points given to a party under the threshold are lost.

#### Counting by hand
A check is not worth a fixed number of points: its worth depends on how many parties the same ballot checked. Counters work in three steps:

1. **Sort.** Put each ballot on a pile by how many parties it checks: 1, 2, 3, and so on.
2. **Tally each pile.** In each pile, count each party's checks, as with today's ballot.
3. **Weight and add.** A party's points are 12 × its checks in the 1-party pile, plus 6 × its checks in the 2-party pile, 4 × the 3-party pile, 3 × the 4-party pile, and so on. Multiplying happens once per pile, not once per ballot.

The ballot is as easy to fill in as today's, and no set of checks is invalid. The work moves to the counters, who must sort before they tally and keep a separate tally for each pile. A ballot that checks 5 parties (2.4 points each) or 7 or more gives fractions, which are added as decimals at the end.

### Closed-List Cumulative Voting (12-Point Budget + Sainte-Laguë) for National Party List seats
Each voter has a budget of 12 points and decides how to divide them among the parties: all 12 to one party, or any split, such as 8 and 4, or 6, 3 and 3. Unlike equal-split approval, the voter chooses how much each party gets. The parties' lists are closed, as today.

1. Each ballot gives up to 12 whole points to one or more parties. Points left unused are not counted.
2. Each party's points are added up across all ballots.
3. Parties at or over the national seat threshold (their share of all points) share the seats in proportion to their points by the Sainte-Laguë method, as in closed-list PR. Each party's seats go to the top of its list.

Example: 8 seats and 100 voters.

| Voters | Points | A | B | C |
|---|---|---|---|---|
| 50 | A 12 | 600 | | |
| 20 | B 12 | | 240 | |
| 20 | A 8, C 4 | 160 | | 80 |
| 10 | B 3, C 9 | | 30 | 90 |
| **Points** | | **760** | **270** | **170** |
| **Seats** | | **5** | **2** | **1** |

The 10 voters who mainly back C gave it 9 of their 12 points; under equal-split approval they could only have given B and C 6 each.

Why it matters: voters can support several parties and say how strongly. The cost is a harder ballot: numbers that must add up to 12 invite mistakes, and points given to a party under the threshold are lost.

#### Designing a ballot without mental math
The ballot should keep the count on the paper, not in the voter's head. Instead of writing numbers, the voter marks points:

| Party | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | Points |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | ● | ● | ● | ● | ● | ● | ● | ● | ○ | ○ | ○ | ○ | 8 |
| B | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | 0 |
| C | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● | ● | ● | ● | 4 |

- **One column per point.** The ballot has 12 numbered columns, and the voter fills one circle in each column they want to use. Each mark is one point, so a party's points are just its marks. The ballot cannot hold more than 12 points, and there is no total to add up.
- **Each column counts on its own.** A column with two marks loses only that one point, and an empty column is an unused point. A slip never spoils the whole ballot.
- **Columns in groups.** Shading the columns in groups of 3 (1–3, 4–6, 7–9, 10–12) makes common splits easy to mark without counting: one group is 3 points, two groups 6, three groups 9. Since 12 divides by 2, 3, 4 and 6, even splits among up to 4 parties, or 6, line up with the groups.
- **A one-party shortcut.** A voter who backs one party can mark a single "All 12 points" circle beside it, as on today's ballot. A ballot that marks a shortcut and also marks columns is counted by its columns, so the shortcut never adds points.
- **Ballot-marking devices.** Where voting uses a screen, it shows the points left, will not accept a 13th point, and prints the same grid so the paper record can be counted by hand.

#### Counting by hand
On the grid ballot every mark is one point. Counters work in two steps:

1. **Check the columns.** Strike out any column with two or more marks; it counts for no party. A ballot with only an "All 12 points" mark counts as 12 marks for that party.
2. **Tally the marks.** Add each party's marks to its total. There is no sorting and no multiplying, and every total is a whole number.

Each ballot takes longer to read than today's, since it can carry up to 12 marks, but every ballot is read the same way. Compared with equal-split approval:

| | Equal-split approval | Cumulative voting |
|---|---|---|
| Filling in | Check any parties; nothing to add up | Mark up to 12 points; the grid stops the voter going over |
| Spoiled marks | None: any set of checks counts | A column with two marks loses that one point |
| Sorting | Into piles by number of checks | None |
| Tallying | Each party's checks, pile by pile | Each party's marks |
| Arithmetic | Multiply each pile by 12, 6, 4, 3 … and add | Add only |
| Split on one ballot | Always equal | As the voter chooses |

## Running the Python Simulator
`starrrv.py` runs the same simulation as the web version from the command line, prints each system's seats by party and saves the comparison chart, one panel per system, as `result.png`.

The project uses [uv](https://docs.astral.sh/uv/) to manage Python and its dependencies (`pyproject.toml` / `uv.lock`). `uv run` creates the `.venv` environment on first use:

```bash
uv run starrrv.py -v 10000 -p 6 -d 79 -n 39 -m 0.7 -s 0.42 -t 0.05
```

(`requirements.txt` is a conda environment export: `conda create --name starrrv --file requirements.txt`.)

| Argument | Default | Description |
|---|---|---|
| `-o`, `--output` | `./results/` | Folder to save the result chart (`result.png`) in. Created if it does not exist. |
| `-v`, `--voters` | `10000` | Number of voters per district. |
| `-p`, `--parties` | `6` | Number of parties. Party A and Party B are the two major parties; other parties with even indexes (C, E, ...) are in Party A's coalition, and odd indexes (D, F, ...) are in Party B's. |
| `-d`, `--districts` | `79` | Number of district seats. |
| `-n`, `--national` | `39` | Number of national party list seats. |
| `-m`, `--major` | `0.7` | Share of voters who support one of the two major parties in an FPTP election (0-1). |
| `-s`, `--star` | `0.42` | Share of major party voters who would score minor party candidates higher under STAR (0-1). |
| `-t`, `--threshold` | `0.05` | Minimum national share (0-1) a party needs to be eligible for national seats. For RRV this is the party's share of all scores; for the FPTP party list and MMP it is the party's share of list votes. |
| `--save` | off | Save the generated ballots. Not implemented in this version. |

The simulation uses a fixed random seed, so the same arguments always produce the same result.

### Crossover sweep chart
`star_sweep.py` runs the STAR district elections over a range of crossover values (`--star` in `starrrv.py`) and saves `star_sweep.png`, the chart in [Why the change is so steep](#why-the-change-is-so-steep):

```bash
uv run star_sweep.py --min 0.35 --max 0.50 --step 0.005
```

It accepts `-o`, `-v`, `-p`, `-d` and `-m` with the same meaning and defaults as `starrrv.py`, plus:

| Argument | Default | Description |
|---|---|---|
| `--min` | `0.35` | Lowest crossover value. |
| `--max` | `0.50` | Highest crossover value. |
| `--step` | `0.005` | Step between crossover values. |
| `-c`, `--compare-voters` | `1000` | Voters per district for the dashed comparison line. |

## Taiwan Simulator
[`starrrv_taiwan.html`](https://hansioux.github.io/starrrv/starrrv_taiwan.html) re-runs Taiwan's elections with STAR voting and compares the result with what actually happened. The buttons at the top of the page pick the race and the year (or `?type=legislative` / `?type=presidential` and `?year=` in the URL); coalition setups are saved separately for each election.

**Legislative Yuan** (2008, 2012, 2016, 2020, 2024: 73 districts, 34 party list seats, 5% threshold, 6 indigenous seats): STAR districts with an RRV, closed-list (Sainte-Laguë), equal-split approval or cumulative voting party list, compared with the actual FPTP + party list result and with MMP.

- **STAR + Closed-List PR:** the party list uses a closed list, as Taiwan's does today: each ballot is one vote for one party, and seats go to parties over the threshold by the Sainte-Laguë method (divisors 1, 3, 5, …) instead of largest remainder. The simulation uses the actual party list vote at every crossover setting: the ballot is the same, and a vote for a small party is wasted if the party misses the threshold, so voters have no new reason to vote for small parties. The list seats differ from the actual ones only where Sainte-Laguë rounds differently from largest remainder. District seats are the same STAR results as in STAR + RRV.
- **STAR + Equal-Split Approval:** each ballot checks every party it scores 3 or more and splits its 12 points evenly among them; parties over the threshold (share of all points) win seats by Sainte-Laguë. At 0% crossover a ballot checks only the voter's favorite party, so the points follow the actual party list vote. Crossover voters score their coalition partners 3–5 and their major party 1, so their 12 points are split among the partners. District seats are the same STAR results as in STAR + RRV.
- **STAR + Cumulative Voting:** each ballot gives its 12 points to the parties it scores 3 or more, in proportion to those scores and rounded to whole points (scores 5 and 3 give 8 and 4 points); parties over the threshold (share of all points) win seats by Sainte-Laguë. At 0% crossover a ballot gives all 12 points to the voter's favorite party, so the points follow the actual party list vote. Crossover voters give their points to their coalition partners, more to those they score higher. District seats are the same STAR results as in STAR + RRV.

- **Ballots from real results:** each simulated voter has a district vote and a party list vote, sampled from that district's actual results. Only the totals of each are published, so votes are paired first within the same party, then within the same coalition, then in proportion. The party list vote is treated as the voter's favorite party.
- **Coalitions:** the KMT leads the blue coalition (with the TPP) and the DPP leads the green one. Voters score their coalition's other parties and candidates above the rest. You can set the coalition of each party and candidate, then save setups in the browser or export/import them as JSON files.
- **Map:** an interactive map of the 73 districts, colored by STAR winner, actual winner, STAR finalists or changed seats. Select a district to see its STAR scoring round and runoff next to the actual result.
- **Indigenous seats:** kept at their actual results in every system.

**President** (1996 to 2024): the national race under STAR, compared with the actual plurality result.

- **Ballots from real results:** each of the 368 townships is simulated like a district, and the national result adds up every township's ballots, weighted by its real valid votes. From 2012 the party list election was held the same day, so each presidential vote is paired with a party list vote from the same township, which gives the voter's favorite party; before that the favorite is the candidate voted for. Voters are scored with the same rules and coalition settings as in the legislative races.
- **National result:** the STAR scoring round and runoff, next to the actual result.
- **Township map:** colored by local STAR winner, actual winner, which national finalist each township prefers in the runoff, or changed townships. Townships merged or renamed since an election are shown with their current borders.
- **Head-to-Head:** every pair of candidates, and the Condorcet winner if there is one.
- **Spoiler Test:** who would win under plurality and under STAR if each candidate had not run.
- **Split Tickets** (2012 on): each candidate's presidential vote next to their party's list vote, and the estimated presidential vote of each party's list voters.

**Mayors** (直轄市長 and 縣市長, 2005 to 2026): every special municipality mayor and county magistrate or city mayor race under STAR, compared with the actual plurality result. Before 2014 the special municipalities voted in a different year (2006, 2010) from the counties (2005, 2009), so those years show only their own races.

- **Ballots from real results:** each race is simulated township by township, as in the presidential races. There is no party list vote on the same day, so a voter's favorite is the candidate they voted for.
- **Map:** the menu on the map switches between all of Taiwan (each race colored by its result) and one city or county, shown township by township. Head-to-Head and the Spoiler Test show the selected race.
- **Races Won:** races won by each coalition and party under STAR and under plurality.

**Councils** (直轄市議員 and 縣市議員, 2005 to 2026): every council district re-run with six systems, compared with the actual single non-transferable vote (SNTV) result. All use STAR in one-seat districts. In districts with several seats, every ballot is for candidates, with party and coalition counting through the voter's scores: **STAR / RRV** scores every candidate, **STAR / Open-List PR** is one vote for one candidate, and **STAR / Equal-Split Approval** and **STAR / Cumulative Voting** give 12 points to candidates, each filling seats either by party or by candidate.

- **Ballots from real results:** a voter's favorite is the candidate they voted for; they score their party's other candidates 4, and coalition partners as in the other races. Indigenous districts overlap the regular ones, so they are simulated and counted but listed only in the district menu, not drawn on the map.
- **Open-List PR:** each candidate's vote is their actual vote, at every crossover setting, as in the Legislative Yuan. Votes are pooled by party (an independent is a party of their own); the district's seats go to the parties by Sainte-Laguë (no threshold; a party that has a seat for every candidate it runs drops out), then to each party's candidates with the most votes.
- **Equal-Split Approval and Cumulative Voting:** a ballot gives its 12 points to the candidates it scores 3 or more: equal-split approval splits them evenly, cumulative voting in proportion to the scores, in whole points. At 0% crossover that is the candidate the voter chose (5) and the other candidates of their party (4); crossover voters give their points to coalition partners' candidates. Each fills seats two ways: **by party**, seats shared among the parties by Sainte-Laguë on their candidates' points, then to each party's candidates with the most points; **by candidate**, the candidates with the most points win, whatever their party (cumulative voting's traditional form, in which a party whose voters spread or pile up their points badly can lose seats, as under SNTV). Ties go to the candidate with more actual votes.
- **Map:** the menu switches between all of Taiwan and one city or county's council districts, colored by the largest party under each system or SNTV, or by the seats each system changes. Select a district to see each candidate's votes, average score, share of the equal-split and cumulative points, the round RRV elected them in and whether each system elects them, with each party's seats and share of the votes or points under the systems that fill seats by party.
- **Seat Summary:** seats by coalition under each system and SNTV.

All races:

- **Sharing:** the Share button at the top of the results copies a link that holds the election, the parameters and the coalition settings of the last run. The simulation is seeded, so whoever opens the link sees the same result.
- **Language:** the page is shown in Traditional Chinese when the browser's language or locale is Traditional Chinese (zh-TW, zh-HK, zh-MO, zh-Hant) or its region is Taiwan, and in English otherwise. The 中文 / English button switches languages and remembers the choice; `?lang=zh` or `?lang=en` in the URL also sets it.

The Central Election Commission's polling station results (xls and ods files from db.cec.gov.tw) are in `data/taiwan/<year>/legislative/`, `presidential/`, `mayor/` and `council/`. The local election folders split into the special municipalities (`直轄市長/`, `直轄市議員/`) and the counties (`縣市長/`, `縣市議員/`); each also has the CEC's candidate list (`候選人得票*.json`), which gives every candidate's party, district and whether they were elected, since some years' station files give names only. The CEC lists no files for the local elections before 2005. Legislative Yuan elections before 2008 (1995, 1998, 2001, 2004) used multi-member districts (SNTV), so their files are kept but not simulated. `taiwan_data.py` builds the page's data files from them and the Ministry of the Interior's village boundaries ([taiwan-atlas](https://github.com/dkaoster/taiwan-atlas), downloaded on first run):

- `data/taiwan/<year>/legislative_<year>.js`, `presidential_<year>.js`, `mayor_<year>.js` and `council_<year>.js`, one per election.
- `data/taiwan/townships.js`, the township map shared by the presidential and local races.

Villages are grouped into districts using the CEC's polling station data, so districts that split a township are drawn correctly. Older county and township names (such as 臺北縣板橋市) are matched to today's (新北市板橋區).

```bash
uv run --group taiwan taiwan_data.py                     # every election
uv run --group taiwan taiwan_data.py legislative 2020    # one election
uv run --group taiwan taiwan_data.py presidential        # every presidential race and the township map
uv run --group taiwan taiwan_data.py mayor council       # every mayor and council election
```
