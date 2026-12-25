# Data

`raw/flights.csv` holds 2,376 rows. Each row is what one website said about one flight: scheduled and actual departure and arrival. It covers 100 real US flights and 38 websites, collected around 1 December 2011.

- **Collected by** Xian Li, Xin Luna Dong, Kenneth Lyons, Weiyi Meng and Divesh Srivastava for *Truth Finding on the Deep Web: Is the Problem Solved?* (PVLDB 6(2), 2012).
- **This copy** is `datasets/flights/dirty.csv` from [BigDaMa/raha](https://github.com/BigDaMa/raha) (Apache-2.0), unchanged.

That repository also has an answer key, `clean.csv`. It is not used here, for two reasons:

1. It is the airlines' own values. All 386 times shown by the airline websites (`aa`, `ua`, `CO`) equal the key, so scoring a pipeline that reads those websites against it would always look perfect.
2. The airlines left 14 actual times blank. In all 14 the key repeats the scheduled time, which is a guess.
