# What makes a good conversation partner

Research notes behind the co-host's pacing and persona. The goal: a co-host that's good company while someone plays, not one that fills every gap.

## Findings

**1. Fast replies are normal, but filling every pause isn't the goal.**
Across 10 languages, people take turns with very short gaps (most transitions in roughly 0-200 ms) and avoid both overlap and long silence ([Stivers et al., 2009](https://pubmed.ncbi.nlm.nih.gov/19553212/)). That norm is for two people *talking to each other*. Watching something together is different: the activity carries the moment, and talk happens around it.

**2. Between people who know each other, silence is comfortable.**
Between strangers, even a ~4-second silence can feel like rejection ([Koudenburg, University of Groningen](https://www.rug.nl/gmw/research/psychology/mindwise/mindwise-blog/it-has-been-smooth-talking-to-you)). Between close friends, long gaps aren't rated as awkward ([Dartmouth study, via Stylist](https://stylist.co.uk/life/silence-conversation-gaps-friends-strangers/785891)), and couples' freely chosen shared silences go with positive feelings ([Weinstein et al., 2024](https://link.springer.com/article/10.1007/s11031-024-10078-x)). A co-host that acts like a friend should be at ease with quiet.

**3. Good commentators let the moment breathe.**
Broadcasters treat silence as a tool: let a big moment land, don't state the obvious, don't talk into every gap ([Joe Buck on dead air](https://awfulannouncing.com/espn/joe-buck-dead-air-on-broadcasts-doesnt-exist-anymore.html); [Shalthis on shoutcasting dead air](https://rocket-league.com/news/shalthis-says-a-lesson-in-shoutcasting-dead-air-followup)). This is practitioner advice, not research, but it maps directly onto co-watching a game.

**4. Say enough, and only what's relevant.**
Grice's maxims of conversation: be as informative as needed *and no more*, be relevant, be brief and clear ([Cooperative principle](https://en.wikipedia.org/wiki/Cooperative_principle)). A line that adds nothing breaks the "no more than needed" rule.

**5. Follow-up questions make people like you.**
People who ask more questions, especially follow-up questions about what the other person just said, are better liked; people don't expect this effect ([Huang et al., 2017](https://dash.harvard.edu/handle/1/35647952)). Too many questions, or repetitive ones, can backfire ([APS summary](https://psychologicalscience.org/news/minds-business/asking-questions-increases-likability.html)).

**6. Keep the focus on the other person.**
"Support responses" keep attention on the speaker; "shift responses" turn it to yourself ([Conversational narcissism](https://www.wikipedia.org/wiki/Conversational_narcissism)). Shifts are fine in balance, but a co-host that keeps steering to its own bits is tiring.

**7. Show you heard by using what was said.**
Short acknowledgments ("mm-hm") signal attention but carry little ([Backchannel](https://www.wikipedia.org/wiki/Backchanneling)). Listening comes through more when the reply picks up something specific that was just said ([Collins, via UCLA Anderson Review](https://anderson-review.ucla.edu/the-listening-gap-speakers-assume-theyre-heard-the-spoken-to-often-feign-attentiveness/)).

**8. Sharing an activity is a "continuing state of incipient talk".**
People who are together for a while, riding in a car or watching someone play, aren't in one long conversation. They're in a state where talk can start or stop at any moment without greetings or closings, so silences aren't gaps that need filling ([Schegloff & Sacks, 1973, "Opening up closings"](https://doi.org/10.1515/semi.1973.8.4.289)). What breaks it is not silence but seeming absent: not answering, or not reacting when something happens.

**9. Small reactions to events show you're there.**
"Oof", "whoa", "oops": Goffman called these *response cries*, short sounds tied to an event that let others see you're following along, without starting a conversation ([Goffman, 1978, "Response cries"](https://doi.org/10.2307/413235)). This is the cheapest way to stay present: a few words at the moment it matters, not a sentence.

**10. Closeness grows from gradually deeper sharing.**
Pairs who took turns sharing steadily more personal things felt much closer afterward than pairs who made small talk for the same time ([Aron et al., 1997](https://doi.org/10.1177/0146167297234003), the origin of the "36 questions"). For a co-host, the deeper lines (a feeling, a pattern noticed over the stream, a callback) are what make it feel like a friend, but they come now and then, after a lull, not during the action.

## How this shapes the co-host

- **It may stay silent.** After a pause, the model either speaks or replies `(pass)`. It speaks only with a real question, an idea, a joke worth making, or an insight about what it heard or saw. Being spoken to directly always gets an answer (`specs/answer-when-asked.md`).
- **Silence is the default during play.** When the streamer is quiet, it only speaks if something on screen is worth it (finding 3), and less often (longer idle wait).
- **The longer it's been quiet, the lower the bar** (findings 8-10, `specs/presence-pacing.md`):
  - any time: a short reaction to a big moment (death, win, boss, surprise), a few words (finding 9)
  - after ~2 minutes without a word: a light check-in or comment, so it doesn't seem to have left (finding 8)
  - every ~6 minutes, in a calm moment: one reflective line from the stream so far: a feeling, a pattern, a callback (finding 10)
- **Questions are follow-ups**, about what was just said or done, and not every line (finding 5).
- **Focus stays on the streamer and the game**, not the co-host's own bits (finding 6).
- **No filler or narration.** No "nice", no describing what's obviously on screen (findings 3, 4).
- **Lines pick up something specific** that was said or shown (finding 7).
