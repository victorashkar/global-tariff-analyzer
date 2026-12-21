# Benchmark results

Written by `python benchmarks/run.py` on 2026-12-20 (Python 3.9.6, Darwin arm64).

| Measure | Result |
|---|---|
| Chatbot: answerable questions answered from an expected source | 37 of 39 |
| Chatbot: expected source is the first line | 36 of 39 |
| Chatbot: questions outside the sources that were refused | 9 of 11 |
| Chatbot: answer lines without a citation | 0 |
| Chatbot, new set of two-country questions: both countries read in the order named | 13 of 13 |
| Chatbot, new set of two-country questions: every figure as checked by hand | 13 of 13 |
| Chatbot: time per question, median / 95th percentile | 0.3 ms / 1.6 ms |
| Event study on synthetic data: mean estimate of a planted -1.0 | -0.968 |
| Event study on synthetic data: planted effect found | 95.0% of 200 trials |
| Event study on synthetic data: false alarms (5% expected) | 6.5% |
| Synthetic events, normal spread, t / rank / sign test: effect of 0.8 found | 69.3% / 65.9% / 49.4% |
| ... false alarms (5% expected at most) | 3.9% / 3.3% / 2.6% |
| Synthetic events, heavy spread, t / rank / sign test: effect of 0.8 found | 35.1% / 42.0% / 40.7% |
| ... false alarms, heavy spread | 3.9% / 4.9% / 4.3% |
| Scenario with both sides and 4,000 draws each | 3.6 ms |
| Map measure for all countries | 2.2 ms |
| Load all stored data | 6583 ms |
| Build the search index (4486 passages) | 309 ms |
| Countries and territories with rates charged on all partners | 186 of 235 |
| ... with rates charged on US goods | 185 of 234 |
| ... with ordinary US rates on them | 217 of 234 |
| ... under a live country-wide US heading | 86 |
| Missing figures without a stated reason | 0 |
| HTS chapter 99 headings whose rate text was not read | 65 of 637 |
