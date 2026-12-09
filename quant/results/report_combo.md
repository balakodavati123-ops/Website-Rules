# Strategy by market type and big days, walk-forward on real NIFTY option prices

519 days, 2024-10-01 to 2026-11-17; tested out of sample 2025-04 to 2026-11. One lot a trade, full costs.

| Version | Trades | Won | Profit factor | Avg win / avg loss | Net | Without 5 best each year | Worst drawdown | Lowest account (from Rs 1 L) |
|---|---|---|---|---|---|---|---|---|
| One rule for every day | 324 | 45.1% | 0.9 | 1.1 | -39892 | -108399 | -70936 | 58334 |
| India VIX mode x DTE (earlier desk study) | 253 | 45.1% | 0.97 | 1.19 | -9224 | -79658 | -47763 | 74143 |
| Last month's market type x DTE | 283 | 39.9% | 0.84 | 1.27 | -57741 | -123400 | -70051 | 40528 |
| Market type x DTE, no trade on big days | 227 | 43.6% | 0.98 | 1.27 | -5264 | -69178 | -68307 | 33061 |
| Market type x DTE, big days get their own rules | 268 | 43.3% | 0.96 | 1.26 | -12571 | -76486 | -72168 | 29200 |
| Market type x VIX mode x DTE | 175 | 36.0% | 0.72 | 1.28 | -70693 | -131660 | -78775 | 26344 |
| This month's type known in hindsight x DTE (NOT tradable) | 291 | 44.7% | 0.89 | 1.1 | -44683 | -121309 | -68424 | 43036 |
| Market type x DTE + big-day rules, may also SELL the straddle (research only) | 323 | 53.6% | 0.99 | 0.86 | -3805 | -75996 | -62332 | 76935 |

Worst drawdown by days to expiry (Rs):

| Version | DTE 0 | DTE 1 | DTE 2 | DTE 3 | DTE 4 |
|---|---|---|---|---|---|
| One rule for every day | -14933 (61 tr, net 5012) | -27587 (75 tr, net -6336) | -17827 (68 tr, net 10040) | -60056 (66 tr, net -59717) | -17031 (54 tr, net 11108) |
| India VIX mode x DTE (earlier desk study) | -32393 (58 tr, net -24087) | -18457 (54 tr, net 16389) | -22232 (57 tr, net 5681) | -17956 (45 tr, net 7018) | -25292 (39 tr, net -14226) |
| Last month's market type x DTE | -22698 (60 tr, net -522) | -41603 (64 tr, net -15363) | -29554 (59 tr, net -14517) | -19832 (58 tr, net -19832) | -18296 (42 tr, net -7506) |
| Market type x DTE, no trade on big days | -19738 (49 tr, net -10601) | -15955 (48 tr, net -7920) | -28586 (45 tr, net 5080) | -22595 (50 tr, net 2619) | -10158 (35 tr, net 5558) |
| Market type x DTE, big days get their own rules | -18997 (55 tr, net -9806) | -17308 (58 tr, net -3568) | -28586 (53 tr, net 17667) | -25976 (61 tr, net -16401) | -17594 (41 tr, net -464) |
| Market type x VIX mode x DTE | -23147 (36 tr, net -18712) | -22127 (39 tr, net -16414) | -25642 (42 tr, net -21835) | -21307 (30 tr, net -8201) | -13287 (28 tr, net -5531) |
| This month's type known in hindsight x DTE (NOT tradable) | -47234 (58 tr, net -25718) | -42837 (61 tr, net -4293) | -47879 (59 tr, net -16579) | -21130 (61 tr, net -18809) | -12540 (52 tr, net 20716) |
| Market type x DTE + big-day rules, may also SELL the straddle (research only) | -25593 (60 tr, net -4741) | -26406 (76 tr, net -7873) | -20859 (68 tr, net 57810) | -15348 (68 tr, net -11524) | -43447 (51 tr, net -37476) |

Fixed rules, whole period, worst drawdown by days to expiry (Rs):

| Rule | Trades | Won | PF | Net | Without 5 best each year | DTE 0 | DTE 1 | DTE 2 | DTE 3 | DTE 4 |
|---|---|---|---|---|---|---|---|---|---|---|
| atm|09:20|TP50|SL35 | 519 | 32.8% | 0.68 | -264446 | -390474 | -86778 (net -76426) | -66090 (net -58272) | -67171 (net -39541) | -62265 (net -49582) | -52856 (net -40624) |
| lean_100|10:30|TP50|SL35 | 519 | 33.9% | 0.72 | -213980 | -333141 | -53913 (net -27939) | -53333 (net -53333) | -58683 (net -49858) | -51049 (net -38848) | -48260 (net -44002) |
| dir_with|09:20|TP50|SL35 | 332 | 41.9% | 0.94 | -33720 | -128060 | -29995 (net -16139) | -26736 (net 2079) | -21121 (net 44599) | -48288 (net -26974) | -39613 (net -37284) |
| dir_against|09:20|TP50|SL35 | 332 | 35.2% | 0.79 | -120985 | -221940 | -35520 (net -35520) | -32194 (net -14918) | -56068 (net -44955) | -54354 (net -34618) | -47615 (net 9026) |
| short_atm|09:20|TP35|SL50 | 519 | 63.0% | 1.14 | 88051 | -1284 | -20631 (net 46726) | -29467 (net 23661) | -39247 (net 217) | -23590 (net 9123) | -44709 (net 8324) |

Fixed rules on each kind of day (days won / days, net Rs):

- atm|09:20|TP50|SL35: RBI policy 3/13 -24444; Union Budget 1/2 1203; after Fed decision 6/18 -5199; month: SIDEWAYS 129/384 -201745; month: TRENDING DOWN 29/96 -40272; month: TRENDING UP 12/39 -22429; news shock open 14/34 -26535; normal 146/452 -209472
- lean_100|10:30|TP50|SL35: RBI policy 5/13 3283; Union Budget 1/2 3479; after Fed decision 3/18 -14800; month: SIDEWAYS 126/384 -192581; month: TRENDING DOWN 40/96 -9762; month: TRENDING UP 10/39 -11636; news shock open 12/34 -7176; normal 155/452 -198766
- dir_with|09:20|TP50|SL35: RBI policy 2/6 -7102; Union Budget 1/2 930; after Fed decision 3/11 -8306; month: SIDEWAYS 98/241 -40330; month: TRENDING DOWN 31/71 -835; month: TRENDING UP 10/20 7446; news shock open 13/33 -17533; normal 120/280 -1708
- dir_against|09:20|TP50|SL35: RBI policy 0/6 -21996; Union Budget 0/2 -11247; after Fed decision 6/11 13954; month: SIDEWAYS 90/241 -61421; month: TRENDING DOWN 25/71 -17780; month: TRENDING UP 2/20 -41783; news shock open 13/33 -7344; normal 98/280 -94352
- short_atm|09:20|TP35|SL50: RBI policy 9/13 19703; Union Budget 1/2 -2179; after Fed decision 12/18 -757; month: SIDEWAYS 239/384 72667; month: TRENDING DOWN 63/96 6924; month: TRENDING UP 25/39 8459; news shock open 18/34 12126; normal 287/452 59158

Days: {'big: news shock open': 34, 'big: normal': 452, 'big: scheduled event': 33, 'event: RBI policy': 13, 'event: Union Budget': 2, 'event: after Fed decision': 18, 'month: SIDEWAYS': 384, 'month: TRENDING DOWN': 96, 'month: TRENDING UP': 39}

NIFTY 09:20 to 15:20 move (average size): {"RBI policy": {"days": 9, "avg": 0.26}, "after Fed decision": {"days": 11, "avg": 0.45}, "news shock open": {"days": 25, "avg": 0.63}, "normal": {"days": 270, "avg": 0.37}}
