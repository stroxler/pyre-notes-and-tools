# Title

Prompt less and think more with executable specs: Lessons from Pyrefly, learned the hard way


# Duration

30 minutes

# --------------------------


# Audience

This talk is for engineers who build systems where bugs may not be obvious, including
- Users of coding agents looking for an alternative to markdown specs
- People building distributed or concurrent algorithms in Python
- People working on other kinds of infrastructure, including custom agents

No formal methods background is needed.

# Abstract

Have you ever hit a bug in your software that was hard to reproduce - maybe a production
problem related to failed requests, or unreliable results when using parallelism?

I struggled for a long time with nondeterminism in Pyrefly (a fast and heavily
parallel Python type checker), and spent months working on a solution that
couldn't work. I eventually came up with a better solution but still found myself
chasing down bugs in the implementation, and I finally turned a corner when I
remembered learning about executable specs: tools like Quint that let you
mathematically model high-level algorithms and stress-test them.

Along the way, I realized two things:
- I could have saved those months working on a wrong solution and several
  weeks spent analyzing debug logs if I had reached for these tools earlier. There
  is a 3-node graph where my first algorithm doesn't work, but I couldn't think of
  the specific pattern!
- Even once I had the right design, an executable spec is an incredibly
  valuable way of describing how we intend our software to behave when
  working with coding agents.

This talk introduces [Quint](https://quint.sh/), one of several tools for writing
executable specs to help with designing and understanding software. I'll walk
through three simple Python examples to understand how Quint works, and show a pair
of models illustrating how executable specs helped me work on Pyrefly and how it
could have saved me far more time if I'd reached for it earlier.

# What Attendees Will Learn

How mathematical logic can be used to describe software precisely, but with very
little detail.

How making that logic machine-readable can help us learn from and
stress-test our designs before we start coding, and can uncover some kinds of
bugs like race conditions that are very hard to find with unit tests.

How coding agents change the tradeoffs of using these tools: learning to use them
has never been easier, and the payoff has increased because the resulting models
are very precise and can be very useful in guiding implementation.

When to consider reaching for executable specs.

# Why this talk matters now

Concurrency and distributed systems have long been niche problems in Python.
But due to Python being the language of choice in ML and the scale of ML systems
becoming so large, more and more Python devs are dealing with distributed
training, or exploring the limits of performance with free-threading. Suddenly
the classic use case for model checkers (testing concurrent systems) isn't so niche.

At the same time, we're now faced with serious questions about how to even work
anymore, with coding agents often writing code. Many of us, myself included,
find ourselves working mostly through prompts and Markdown docs with long
feedback loops. I find this deeply unsatisfying at times; it robs me of flow
state and immersion in the problem and leads to cognitive debt.

I hope that executable specs can bring back more of the joy of programming:
the flow experience of working directly with the details of code with AI as a buddy and not a minion, the
satisfaction of rapid feedback we get when we can see how our decisions
influence system behaviors, and the joy of discovery when we see something
surprising and learn something new about the problem we are solving.

These tools aren't widely used in the Python community today, and this is why I
want to share my experience using them in Pyrefly.

# Select references

Some resources on lightweight formal methods:
- [Thinking Above the Code](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/07/leslie_lamport.pdf), by Turing Award winner Leslie Lamport, creator of TLA+
- [An AWS whitepaper on lightweight formal methods](https://www.amazon.science/publications/using-lightweight-formal-methods-to-validate-a-key-value-storage-node-in-amazon-s3) which discusses the use of TLA+ and similar tools like P in system design in S3
- [A Quint team blog about specification, agents, and human judgment](https://quint.sh/posts/bottleneck).

Some books that have shaped my thinking on this topic:
- *The Essence of Software* and *Software Abstractions* by Daniel Jackson
- *Domain Modeling Made Functional* by Scott Wlaschin

# ----------------

# Notes

## A note on terminology

I use the term "executable specs" to refer to specs written with
a class of logical modeling languages for describing high-level designs of software
using mathematical logic. These languages include TLA+, Alloy, Quint, FizzBee,
and others, and they come with tools for simulating systems or exhaustively
searching possible executions ("model checking") that can provide the kind of
feedback that we often think is only possible once the software is written and running.

The term "executable specifications" is borrowed from Quint's docs because there's
no standard description for this group of tools, although many authors have talked
about them as being related. Daniel Jackson and AWS have both used the term
"lightweight formal methods" (distinguishing these spec languages from heavyweight
formal verification of code), and Hillel Wayne has referred to them as "spec
languages".

## Raw Materials for the talk

- [Three Python examples with simple Quint models](https://github.com/stroxler/learn-specification/tree/main/quint/)
- [A Quint model of Pyrefly's old cycle-breaking algorithm and an example that breaks its invariant](https://github.com/stroxler/pyrefly-notes/tree/main/formal-specs/cycle-breaking)
- [The model I built to find bugs in Pyrefly's fixpoint logic](https://github.com/stroxler/pyrefly-notes/tree/main/formal-specs/pyrefly-scc/behavior)


# --------------------------


# Outline

## Background on executable specs (8 minutes)

I spent the better part of a year dealing with concurrency and nondeterminism
problems in Pyrefly. I'll get to the details later, but along the way I remembered
learning about tools like TLA+ and Alloy that use the language of logic to let
us write executable specs of software. (These are often called "lightweight
formal methods"; I'll use Quint's term "executable specs", and say "model
checker" when I mean exhaustive checking of a bounded space.)

Executable specs have some key advantages over natural language:
- The languages help us structure our thoughts:
  - They remove the ambiguity in natural language
  - The resulting artifact is both precise and compact compared to Markdown
- They are machine readable, so we can get *help* understanding them:
  - They have IDE support, so you can navigate through a spec like you would code
  - There are tools for simulation, which can provide *feedback* and show us
    how our software will behave long before we implement. Markdown can't do this!
  - Some of the tools (model checkers) can exhaustively search a space (typically a
    "small world" of toy data) for *all* possible scenarios.
  - This can catch edge cases in the data, and can test all possible event
    orders for things like concurrency bugs

There are a number of (fairly similar) tools for doing this kind of design:
- TLA+ is a classic, long used by AWS and others in industry
- Quint and FizzBee are newer tools inspired by TLA+, with more familiar syntax
- Alloy is quite similar but built on relational logic, and may be a better
  fit for product design (TLA+ has historically been mostly for infrastructure).

I'll focus on Quint but the core concepts apply to all these tools and others.

## An intro to Quint in three examples (12 minutes)

Links to the examples are attached (I'm keeping them out of the outline to keep
it anonymous).

### A flawed lock in free-threaded Python (4 minutes)

A reasonable-looking lock with `functools.lru_cache` which [has a thread-safe data structure, but can still invoke the wrapped function more than once under concurrent calls](https://docs.python.org/3/library/functools.html#functools.lru_cache).

### A broken task structure in LangGraph (4 minutes)

A straightforward implementation of reserving a ticket (an example inspired by LangGraph docs
[here](https://docs.langchain.com/oss/python/langgraph/functional-api#resume-and-checkpointing))
and then confirming it could reserve multiple tickets and lose them if the run
is interrupted and restarted.

### An error in a distributed training run (4 minutes)

The distributed torch [docs](https://docs.pytorch.org/tutorials/advanced/generic_join.html) describe
how synchronization is necessary to avoid stranded batches. This example shows how we can model
this potential problem.


## Pyrefly's fixpoint algorithm (8 minutes)

### Where I lost months of work: Cycle breaking in Pyrefly

Context: in May 2025 Pyrefly was fast but nondeterministic
- We make it fast by racing many threads into the graph of type-check nodes
- But the graph can have cycles (e.g. class attributes that reference one another)

I came up with a cycle-breaking algorithm that got us to beta release. I was
immediately worried that it might not work, but I was stuck:
- we didn't want a fixpoint (the obvious and eventual solution) unless we needed it
- I tried but couldn't think of a counterexample easily
- The counterexample pattern was rare enough in real code that it never came up
  when typechecking Meta's code (which was our most pressing goal at the time)

If I'd used a model checker, I could have saved months: these tools will exhaustively
enumerate small examples (in this case small graphs) and there's actually a
counterexample with just 3 nodes, where there's a specific pattern in the graph

> Quickly skim a Quint model of the Pyrefly stack and cycle-breaking
> Show it finding an invariant violation
> Show an animation of the graph it finds

Because I didn't have this, I implemented cycle breaking. It *almost* worked:
- it was good enough to make Pyrefly deterministic on Meta's code for beta release
- but we still had nondeterminism, e.g. in stress tests against Sympy
- Eventually I spent about a week debugging logs and found a counterexample. Not
  only that, the counterexample I eventually found in real code was quite a bit
  bigger than the actual 3-node minimal counterexample in theory.



### How executable specs saved me: the implementation


Once I had a counterexample I designed an algorithm to find strongly-connected
components and run a fixpoint. This was complicated, a few thousand lines of
Rust implemented over a few weeks.

And it didn't quite work: nondeterminism got much better but wasn't gone, and
I kept finding little bugs in the implementation, which was too big for me
to hold in my head.

At this point, I remembered learning how TLA+ could help and I wrote a spec!
It turned out that at this point, my design was already okay. TLA+ looks pretty
different from Quint, but the underlying logic is very similar. Without worrying
about syntax, let's take a quick look:

> Skim the fixpoint TLA+
> Show a model-checking run with no invariant violations


With the design now checked, I returned to the Rust code. The payoff was quick:
- I'd been prompting agents for weeks based on markdown docs, and had complicated
  code where I kept finding bugs (painfully, by analyzing huge log files).
- As soon as I gave my agent the spec, it started finding simplifications and bugs
  in the code *without any logs*. Sympy checks were running deterministically
  within a week in April, about a month before our v1 deadline. Here's one
  example:
  > Sketch one of the bugs the agent found equipped with a TLA+ spec
- A few months later in July nondeterminism briefly came back, and I once again used
  the spec to help find the bug.

## Conclusion (2 minutes)

It was this experience that motivated my talk: I had heard about the benefits of
executable specs, but never had the energy to learn them. It turns out
it's much easier to get started with agents!

And I discovered that this approach can actually be a big help building code
with agents. It can help us design better software and get implementations
aligned with our intent.

Even more exciting to me is that this is a high-leverage way of *pairing* with
a coding agent: executable specs let us focus on high-level architecture
where we have leverage, but they also have the kind of precision and feedback
loops that coding by hand had. To me, this has the promise of being a way for
me to leverage the magic of coding agents without giving up on the kind of
deep thinking and flow experience that brought me to programming in the first
place.

If that sounds good to you, maybe try writing your next spec as an executable
spec, in a pair-programming session with an agent.
