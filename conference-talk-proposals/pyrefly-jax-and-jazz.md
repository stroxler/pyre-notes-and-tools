# Title

Pyrefly, JAX, and Jazz: exploring generative music by following the tensor shapes

# Duration

30 minutes

# --------------

# Audience

Anyone interested in generative music, or more generally in
learning ML with fun problems and small data (I fit all of these models
on a laptop with no GPU)

Anyone interested in seeing how static tensor shape types work, including
- ML developers using JAX or PyTorch
- Scientists, statisticians, and engineers using NumPy

# Abstract

In 2025, I started learning to play jazz bass. It's been a lot of fun, but
also hard for me: I've played blues guitar for a long time, but jazz demands
a different kind of creativity and a very good ear. The bass player typically
"walks" in swing music, which means improvising a melody composed mainly or
entirely of quarter notes that supports the group and outlines the chords.

I'm decent at basic music theory and I've read a lot of books about how to
walk, but actually making up a good bassline on the spot is not easy: it
takes years of practice to develop the ear and the vocabulary to do well. Ever
since I started, I've wondered if I could use Python to help me better apply
practice techniques from great teachers and improve my skills with ear training.

Lately, the Pyrefly team has been working on static tensor shape types for ML
and scientific computing, and they've been working with the JAX team on stubs
for JAX. I figured this would be a neat project to use agents to try out
generative ML methods and test whether static tensor shapes could help me
understand the code more easily, all while having fun exploring music and
potentially laying a foundation for practice tools I could use every day.

I was amazed how well it worked!
- Generative modeling captured the vocabulary of walking, simple
  statistics accounted for harmonic structure, and methods for
  constraining generative AI outputs let me combine them.
- By combining them thoughtfully, I could get realistic-sounding lines
  that followed the tune but could surprise and delight me.
- By imposing more restrictions on the output, I could get great lines
  demonstrating specific concepts: perfect for the technique of
  "restricted practice" that jazz teachers often recommend

I wanted to share my experience with the Python community and inspire
other people to explore, learn, and have fun with Python. We'll
look at some code, learn some music theory and some ML theory, and
hear some basslines!

# What Attendees will Learn

A little bit about machine learning:
- Simple autoregressive sequence modeling
- Methods for constraining the output of these models
- How static tensor shape types can help us understand the concepts faster and better

And a little bit about music:
- How sequence models apply to melodies
- How simple statistics can capture harmonic structure
- How combining these in creative ways lets us build a whole world of fun practice tools

# Selected References

- [JAX](https://docs.jax.dev/en/latest/) and
  [Pyrefly tensor shape types](https://pyrefly.org/en/docs/tensor-shapes/), which
powered the code for this project and helped inspire me to try it at all.
- [The FiloBass paper and dataset](https://aim-qmul.github.io/FiloBass/), a 2023
open dataset that enabled this project.
- [A survey of constrained generative models](https://ijcai.org/proceedings/2026/864)
which was my main jumping off point for practical use of the generative AI output
- [Generative Deep Learning](https://www.oreilly.com/library/view/generative-deep-learning/9781098134174/),
  a book whose suggestion of music as a good small-data domain helped
  inspire me.

# --------------

# Notes

The raw materials are a weekend project I did on my laptop, no GPU required
- The code, using JAX and Pyrefly shape types, is [here](https://github.com/stroxler/music-tools/tree/main/generating_walking_bass)
- I have a [github.io website](https://stroxler.github.io/music-tools/generating-walking-bass/site/index.html) that explains the math.
  - There's a music viewer / player on the page that can play many samples
  - My favorite is [this one](https://stroxler.github.io/music-tools/generating-walking-bass/viewer/index.html?demo=strategic-practice),
    which specifically shows a tool to help practice some specific strategies for
    walking bass. The resulting lines are very useful for me as a developing bass player.

# --------------

# Outline

## Background (3 minutes)

I started learning jazz bass about 18 months ago, and a key skill is "walking":
outlining the harmony with a melody of mostly quarter notes (in this talk
I'll use only quarter notes) that supports the band and sounds great.

Here's me walking for a few bars of John Coltrane's tune *Blue Train*:
> play a ~10 second video of me walking

I'm still new to this, and I've long wondered if I could use Python to help me
build practice tools to walk better, including:
- The ability to generate bassline ideas for new tunes I'm learning
- The ability to generate *constrained* lines that force me to practice
  specific things like walking using only chord tones. This is called
  *restricted practice* and is widely considered one of the best ways to
  learn improvisation skills like walking bass.
- The ability to generate realistic lines I could use for *ear training*,
  which is when a musician learns to recognize what they hear better and is
  essential for improvising (we must recognize what our "inner ear" hears!)

That's where the idea for this project came from:
- I came across FiloBass, an open dataset of real jazz basslines
- I remembered skimming *Generative Deep Learning* at the library; the author
  mentioned that music is a great domain for small-data models
- I had already been thinking about how I (not an ML developer) could try
  learning some ML, partly as a way of dogfooding Pyrefly's static tensor shape
  types (I work on these for my day job)
- I did some digging online and came across "Constraining Generative Models: A
  Survey from the Constraint Programming Perspective", a paper on combining
  generative sequence models (a class of ML models that includes LLMs but is
  also good for walking bass) with other information: I was curious if this
  might be just what I needed.

This whole project was fun and iterative: every model trained in minutes on
my laptop (with no GPU): it was a great way to learn new ideas quickly and
iteratively with no special hardware.

It worked better than I expected, and I had a blast!

## Autoregressive Sequence Models

The primary approach in language models today is autoregressive transformer models.

### What is a sequence model? (4 minutes)

Show a slide of colored boxes, and an algorithm that looks at the history
and predicts the next box. Very briefly explain loss functions and how we
can optimize them over training data, which is at the heart of ML

Provide links for more background: a 30 minute talk is for inspiration,
not a deep dive.

### How does a GPT-style transformer work? (8 minutes)

We use a GPT-style transformer similar to Andrej Karpathy's nanoGPT. Start by
sketching the math on a slide (but not walking through it) and noting that this
notation is compact and good for researchers, but hard for the average
programmer to look at.

Let's look at the code instead, walking through it and using the tensor
shapes as our guide to understanding the dataflow:
- How linear layers work
- How norm layers work
- How multi-head attention works
- How the causal mask works for autoregressive models
- How it all comes together in the transformer model

## How do we use this to make music?

### The raw output (1 minute)

Training a GPT-style transformer directly on FiloBass captures the structure
of walking bass *melody*, but that data is small and it can't capture the
*harmony*

> Play a sample bassline: I like to call this "noodling bass"

### How can we model real tunes? (4 minutes)

Sketch the idea of constraining sequence model outputs: the sequence model
gives us a distribution, and we can re-weight that distribution.

How should we steer it? Some simple music theory:
- Every measure in a real tune has a chord (a simplification)
- We can measure the distribution of notes in real data on any given chord
- I know, as a student of bass, that the beat matters a lot (especially the
  downbeat, which is usually a chord root), so we can use a distribution per
  *chord and beat* to get more idiomatic lines.

Let's walk through the code quickly!
- The key idea is just multiplying each shape-`[note_choices]` vector from the
  model with a shape-`[note_choices]` vector of probability from our stats and
  music theory.

What do we get?

> Play a sample of a bassline with chord + beat weights.

Pretty cool!

### Let's explore: can this power real practice tools? (6 minutes)

At this point I won't be able to walk through all of the code: it's not that
much, and anyone can learn it, but it would take maybe an hour and some more
probability theory.

But at a high level, we can take the same re-weighting principle we already
saw and combine that with both sampling of outputs and some simple probability
theory about Markov models to steer a model more aggressively.

That lets us do all sorts of cool things (here every example will have
a demo generated bassline) like:
- Make our lines better by anticipating the next downbeat. This approach
  leads to pretty realistic lines great for ear training.
- Using only chord tones, which is a great thing for a beginner like
  me to do because it helps us internalize the harmony.
- Restricting the bassline to walking "stepwise" for a smoother sound
- Building lines around a skeleton of "targets", for example studying
  the bassline from one of the great players and then creating our
  own lines that use the same notes on every downbeat but fill the
  bar in different ways.

## Conclusion (4 minutes)

I found this project really interesting, and I'm excited to build practice
tools using the models I built and explore more ideas like diffusion
models (which are an alternative approach to sequence modeling that might
be better for playing with the idea of theme and variation in music).

But what I really wanted to do was inspire you to try your own learning
project. If you're interested in machine learning:
- Find a problem with small data
- Try prompting an agent to build models, and explain them to you

You might be surprised what you learn. And if you give tensor shape types
a try, I'd love to hear whether they help or get bug reports!

Since I started with me walking on John Coltrane's *Blue Train*, I'll
leave you with a chorus of generated walking bass demonstrating the
practice tools: 4 bars of chord tones, 4 bars of stepwise motion, and
4 bars of free-form improvisation:

> Play a generated line for *Blue Train*
