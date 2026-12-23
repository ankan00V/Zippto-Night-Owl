# How this work was checked

Twenty-two separate AI agents checked this project in seven rounds. None of them was a person, so shared blind spots are possible.

## Round 1: rebuild it without seeing our answers

| Script | What the agent was asked to do | Result |
|---|---|---|
| [twelve_questions.py](twelve_questions.py) | Answer the 12 questions from the raw files in pandas | All 12 match our SQL |
| [experiment.py](experiment.py) | Reanalyse the experiment from the raw files | Same lift and conclusion. Its interval for the lift is 10.1% to 19.8% and ours is 10.0% to 19.7%, because it works on a log scale. It also found that the share of users who ordered before launch differs slightly between groups (86.8% and 85.8%) |
| [business_case.py](business_case.py) | Attack the recommendation as a hostile finance reviewer | The arithmetic held. The plan changed, because four stores in Mumbai lose ₹6,086 and nobody had asked what three would earn |

The scripts are the agents' own code, kept as they wrote it. Only file paths were changed. To run one, put the dataset in `data/raw`, install `requirements-dev.txt`, and run it from the repo root, for example `.venv/bin/python checks/twelve_questions.py`.

## Round 2: read the finished report and use the dashboard

One agent recomputed the numbers from the raw files. One tested the dashboard, comparing its headline figures with direct queries on 18 filter combinations. One read the report as a judge. The headline numbers matched. These problems were found and fixed:

| Problem | Fix |
|---|---|
| The report said three stores beat four on every way of counting. That is false if fewer than 77% of orders stay | The report and the Decision page now show the crossover and the result if no order moves |
| Two-store options scored higher in our own model and were not mentioned | They are in the report, with the reason not to start there |
| The chat dropped words such as "share" and "not" and answered a different question | Such words now change the query, get a refusal, or are named in a warning |
| The memo's break-even used modelled demand but called it "today's" | It now uses actual orders. Round 6 changed this again |
| A store's "covered its costs" count was wrong when one test group was selected | The count is only shown for all orders |
| The refund row in the data quality table mixed counts before and after removing duplicates | Both now count raw rows |

## Round 3: check those fixes

One agent recomputed the memo and report again, one tried to break the chat with more than 120 questions, and one opened the repo as a stranger would. They found more:

| Problem | Fix |
|---|---|
| The "as run" column in the stricter accounting table covered four cities under a title that named two | It now covers Bengaluru and Mumbai only |
| The memo closed two cities before Finance had confirmed the saving, although that decision depends on it most | Both store decisions now wait for Finance, and the memo says how much of the ₹2,300 must stop |
| The stop rule would have kept three stores in Bengaluru even if no order had moved | Each city now has its own line: in Bengaluru where three stores stop beating four, in Mumbai where three stores stop covering their cost |
| The plan simulator compared a plan on strict accounting with a loss on the cost sheet's accounting | Both sides now use the same accounting |
| The chat still gave confident answers to a different question, for example "How much does Mumbai lose at night?" returned all four cities | The rules were rewritten. The questions that broke it are now tests, each compared with its own direct query: [tests/test_ask_review.py](../tests/test_ask_review.py) |

## Round 4: attack the fixed version

One agent recomputed the memo and the plan again. One asked the chat 258 new questions, each with its own query for the right answer.

| Problem | Fix |
|---|---|
| The Bengaluru stop rule was wrong if Zippto pays discounts in full. It said to go back to four stores, which lose money on that accounting | One line of 43 orders for both cities in that case |
| "Two stores each would need 36 orders" was true for Hyderabad only | The report now gives what two stores would earn or lose |
| The memo said how much of the store cost must stop for the closures to pay, but not for the whole plan | The report now gives both: ₹1,324 and ₹1,913 |
| 53 of the 258 chat questions got a confident answer to a different question, such as an average for "the biggest order at night" | The causes were fixed, and the questions are now in [tests/test_ask_review.py](../tests/test_ask_review.py) |

## Round 5: read it as a judge

The report was cut down on 23 December to make it easier to read. Three agents then marked it against the brief, recomputed its numbers from the raw files and edited the wording. The numbers held. The wording did not always:

| Problem | Fix |
|---|---|
| The new text said three stores beat four if 77% of orders "move". The 77% is the share of all orders kept, and 75% are kept even if nobody switches store | Reworded |
| Equal on-time rates in the two test groups were offered as proof that free orders did not slow the shared riders. A shared slowdown would hit both groups alike | It now compares the quietest and busiest store-nights: 80.4% and 79.5% on time |
| The data quality page gave two counts for the same issue without saying why | It now says one is before duplicates are removed |
| The page numbers in the README were out of date | Corrected, and now covered by a test |

## Round 6: the last check before submitting, 23 December

The project was rebuilt from the raw files in a fresh copy of the repo, following the README line by line. Every order, every answer and all text in both PDFs came out the same. The only change was the order of one list that had no sort, and it now has one.

Three agents then reviewed the result: one recomputed the memo and report from the raw files, one reviewed the experiment as a statistician, and one marked it as a judge. A fourth tried to disprove what they found. The numbers held. These were fixed:

| Problem | Fix |
|---|---|
| The memo said the plan breaks even at 66% of today's orders, while its 90% and 75% cases are shares of the orders expected once everyone pays. On that base the figure is 70% | The memo now uses the same base throughout |
| The report did not say how small a lift one week of data can show, so week 16 could be read as proof of no effect | Page 6 now says one week can reliably detect only a lift of about 11% or more. Simulations gave the expected 80% power at that size |
| The Decision page title stated the plan's profit as a fact | It now says "could" |
| The dashboard called the split fair and the report called it mostly fair | Both now say mostly, and why |
| Nothing said that the p-values are corrected for seven tests and the intervals are not | Both the report and the dashboard now do |

## Round 7: one more critique, 23 December

Four new agents each took one part: the chat, the experiment by city, accessibility, and the whole entry as a harsh judge. The judge recomputed numbers from every results page and all matched. The statistician's lift for each city matches ours. These were fixed:

| Problem | Fix |
|---|---|
| The Decision page showed ₹2.76 lakh for one store each in Gurugram and Hyderabad, more than the plan we recommend, without saying each store would need 76 orders a night when the busiest there has had 35 | The row is gone, and the page says why one store per city is left out |
| The Decision page said the plan "makes" ₹2.17 lakh | It now says "would make", and that it assumes 90% of orders stay |
| The report said a single week can "only show" a lift of 11% or more, although week 13 showed 10% | It now says that is the smallest lift one week can reliably detect, and gives the range for week 16 |
| The report did not say whether free delivery worked better in some cities | Page 5 now does. The differences could be chance, and it pays in none of them |
| The chat gave a confident wrong answer to 9 of 152 new questions, such as "How many users are in the control group?" | The causes were fixed. On 40 more questions written afterwards, one was wrong. That is fixed too, and the questions are now tests |
| Charts had no description for screen readers, and one chart showed "could be chance" by colour alone | Every chart has a description, those dots are now hollow, and the weekly lift is also a table |

After round 7, every page was opened at desktop and phone width with each fold-out open, and 363 settings of the controls were tried. None gave an error. These were fixed:

| Problem | Fix |
|---|---|
| On a phone, wide tables inside the fold-outs ran off the side | Each row now shows as a short list |
| A user asked the chat "which city has the lowest daytime orders but highest nighttime". It warned about the word "but" and mixed day and night in one summary | It now sums up day and night separately |
| The same user asked about a "rate" without saying which, and the chat said it did not understand | It now asks which rate is meant |
| "Which hour has high orders but low AOV" got a confident answer about AOV alone | It now says it can only use one measure at a time |

Then the app was tested for failure:

| Test | Result |
|---|---|
| About 15,000 random and hostile questions through the real chat page | No crashes |
| 30 pages opened at the same moment on a local server | All drew within 5 seconds |
| Sky graphics switched off, crashed, or lost midway | The bars and numbers stay, on a plain background |
| A page or one chat answer made to fail on purpose | The page tries again, then points to the report. Other chat answers stay |
| Hindi words mixed into a question | They used to be dropped without a word. Now they are reported |
| Misspelt words such as "bengluru" | Corrected, and the answer says so |
