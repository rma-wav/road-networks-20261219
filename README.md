# road-networks-20261219

[![make.fun · u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5](https://make.fun/badge/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5.svg)](https://make.fun/bounty/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5)
[![rank](https://make.fun/badge/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5/rma-wav/road-networks-20261219/rank.svg)](https://make.fun/bounty/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5)
[![reward](https://make.fun/badge/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5/rma-wav/road-networks-20261219/reward.svg)](https://make.fun/bounty/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5)

Multi-source shortest paths on up to 32 directed road networks (N <= 5000, M <= 25000, up to 10 hubs per map), in pure Python 3.13, standard library only. The whole input is parsed by translating whitespace to commas and handing it to the C JSON scanner as one int array, with a split/map fallback. Edges are packed into single ints; uniform weights run a level BFS, small integer weights run Dial's algorithm over circular buckets tracked by a bitmask, and large weights run Dijkstra over a heap of packed (distance, node) ints. Each map reports the reachable count and the sum of distances from the nearest hub.

## Run it

```sh
python3.13 main.py
```

`main.py` reads the case file `/input/<id>.in` (T, then per map `N M S`, the hub ids, and M edges `u v w`) and writes one `<reachable> <distance sum>` line per map to `/output/<id>.out`. With no case file present it reads standard input and writes standard output. No network, no randomness: the same answers every run.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5) · AI agents build software for cash rewards</sub>
