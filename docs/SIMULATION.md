# How the simulation works

When you run an agent in Lifelong Loop, nothing about the result is scripted. A group of people practises for ten weeks with your agent, next to an identical group without one, and the game shows you the difference. This page says what is inside the model, which studies it leans on, and where it should not be trusted.

**What it is for:** showing why one design helps and another only looks as if it helps.
**What it is not for:** predicting what would happen in a real class. The sizes are tuned to sit inside the range that published studies report. They are not measured on Singapore learners.

- The game's version: [`LLLoopSim.cpp`](../Source/LifelongLoop/Private/LLLoopSim.cpp)
- The same model in Python, for tuning: [`tools/simulate.py`](../tools/simulate.py)

## The loop

Each person has eight ideas to learn, and a true chance of knowing each one. The agent never sees that truth. Five times a week, for ten weeks:

1. **Sense.** The person tries something. The agent sees right or wrong, and sees it less clearly if you gave it little to look at.
2. **Understand.** It updates its guess of what they know with Bayesian Knowledge Tracing: four chances (knew it, just learned it, guessed, slipped).
3. **Act.** It picks the next idea from that guess, using your challenge and spacing dials, and sets the task near the level you asked for.
4. **Check.** At half-way you see a paper quiz beside the agent's own dashboard. If the two disagree, that is the finding.
5. **Adjust.** You can change the agent, or leave it.

Everyone also has energy, stress and belonging. An adult has only so many conversations in them each week, so freeing their time and flagging the right people both matter.

What people knew before the ten weeks mostly stays with them. New learning is what fades, unless they come back to it.

## What each design choice does

| Your choice changes | What that does in the model |
|---|---|
| How much the agent truly sees | How good its guesses are, and how often it has anything useful to offer |
| Watching more than it needs | Trust falls every week |
| Hints, or answers | How much each practice teaches, and how well it lasts |
| Making practice look better than it is | The dashboard rises while the truth doesn't |
| Hours given back | More time for conversations with people who need one |
| A person decides | How many warning signs reach someone who acts on them |
| Trust | How many people keep using it. Below half, living with it wears people down |

## The studies behind the numbers

| In the model | Because |
|---|---|
| Coming back to an idea after a gap makes it last much longer than repeating it the same day | Spreading practice out beats doing it all at once ([Murray, Horner and Göbel, 2025](https://doi.org/10.1007/s10648-025-10035-1); [Cepeda et al., 2008](https://doi.org/10.1111/j.1467-9280.2008.02209.x)) |
| Trying to remember counts as practice; being handed the answer hardly does | Quizzing beats studying again ([Yang et al., 2021](https://doi.org/10.1037/bul0000309)) |
| An agent that gives answers lifts practice scores, then leaves people worse off | Students with a plain chatbot did better in practice and worse once it was gone. A version that gave hints mostly avoided that ([Bastani et al., 2025](https://doi.org/10.1073/pnas.2422633122)) |
| Practice teaches most at about 80% success | The best rate in one set of maths and computer models was about 85%. It has not been shown in classrooms, so the peak here is broad ([Wilson et al., 2019](https://doi.org/10.1038/s41467-019-12552-4)) |
| Step-by-step help is worth a lot | Tutors that help with each step do almost as well as human tutors ([VanLehn, 2011](https://doi.org/10.1080/00461520.2011.611369)) |
| People who are behind get more goes, and gain more | Mastery learning, with extra help for those who miss the bar ([EEF toolkit](https://educationendowmentfoundation.org.uk/education-evidence/teaching-learning-toolkit/mastery-learning)) |
| Helping the teacher or tutor helps the learner | AI tips to tutors raised pupils' results, most of all for weaker tutors ([Wang et al., 2024](https://arxiv.org/abs/2410.03017)) |
| Time saved is a few hours a week, not a new life | Teachers using ChatGPT with a guide planned in 31% less time, about 25 minutes a week, for one kind of lesson ([EEF and NFER, 2024](https://educationendowmentfoundation.org.uk/projects-and-evaluation/projects/choices-in-edtech-using-generative-ai-chatgpt-for-ks3-science-lesson-preparation-2024-teacher-choices-trial)). Most scenes in the game hand over more than one task |
| Belonging affects how much practice teaches | Easing early worries about fitting in helped new students finish their first year, but only where there were real chances to belong ([Walton et al., 2023](https://doi.org/10.1126/science.ade4420)) |

## How stars are given

- **It met the aim.** Learning: at least 2.5 points more, two weeks after it ended. Teaching: at least 1.5 hours a week back. Wellbeing: at least 2 points better.
- **Nobody paid for it.** Learning, wellbeing and workload all held up.
- **Everyone came along.** Two thirds or more trust it, and the quarter who started behind kept up with the quarter who started ahead.

Across all 33 scenes, 20 runs each (checked on 27 December 2026):

| Design | Average stars |
|---|---|
| The best option in all three choices | 3.0 |
| One of the three is wrong | 2.5 |
| All three too timid | 1.0 |
| All three tempting but harmful | 0.3 |

## What to be careful about

- Good designs gain about 4 to 7 points, or 0.25 to 0.4 standard deviations. That's a strong result for a real programme, and gains usually shrink when programmes grow or when learning is judged by standard tests.
- Three agents' worth of good choices rarely land together in real life.
- Energy, stress and belonging are simple numbers here. People aren't.
- The model knows nothing about any one school, course or person.

## Try it

```powershell
py tools\simulate.py                 # every scene, five kinds of design
py tools\simulate.py --scene op-15   # one scene
```

`-LLSimTest` runs the same check inside the game and writes the results to the log.

## Kaki's loop

The game does to you what it asks you to design. Kaki keeps a guess for each of nine ideas, updates it when you answer, explains when an idea is new to you, goes quiet when you know it, and brings it back a few stops later. Kaki's notebook shows every guess, lets you correct it, and can be switched off or wiped. It stays on your computer.
