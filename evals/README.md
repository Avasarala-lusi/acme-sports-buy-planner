# Planning agent evaluation

51 questions a planner might ask, in six groups: looking up a fact, explaining a decision, questions that need several steps, what-if scenarios, change requests, and questions the agent should not answer.

## Result

| Measure | Weeks not used for tuning (WK056, WK063, WK069, WK076) |
|---|---|
| Correct answers | 152 of 153 (51 questions, three times each) |
| Answers containing a number not found in the tool results | 0 |
| Time per answer | 1.8 s median, 4.0 s at the 95th percentile |
| Cost per answer | about $0.0001 |

Model: `gpt-6-luna`, low reasoning effort. Every answer is in [results.json](results.json).

The one miss: asked whether China had room for a lot, the agent read the lot's details but did not run the factory-switch check, and said it could not tell.

## How it is scored

- Expected answers are calculated from the plan tables in [questions.py](questions.py), separately from the agent's tools. A few questions (forecast warnings, delivery risk, plan coverage and factory load after a move) use the same engine functions as the tools.
- Scoring uses fixed rules, with no model as judge: the right numbers, the right names, the right tool, the exact change prepared, and no change prepared when none should be.

## How the score was reached

| Round | Weeks | Correct |
|---|---|---|
| First version | WK019, WK022, WK026, WK030 | 42 of 50 |
| After fixes | same weeks | 51 of 51 |
| First unseen weeks | WK032, WK037, WK041, WK045 | 143 of 153 |
| After more fixes | same weeks | 100 of 102 |
| Final, on new unseen weeks | WK056, WK063, WK069, WK076 | 152 of 153 |

Some early misses were faults in the questions or the scoring rather than the agent, and those were corrected too. One question was reworded after the first unseen round.

**Limits:** the final weeks were new, but the question wording was the same as during tuning, so the score does not show how the agent handles very different phrasing. The data is synthetic and one model was tested.

## Run it

Needs an OpenAI key in `.env`. A full round of 51 questions costs about one cent.

```bash
python -m evals.run
python -m evals.run --weeks held-out --repeat 3 --out evals/results.json
```
