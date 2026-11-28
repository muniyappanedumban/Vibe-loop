# AI and voice support specification (EM-26-010)

This records what the code does today and what it does not do, so that nobody claims more than is built. Status is as of 2026-11-28.

## 1. Principles (enforced in code)
- **No paid AI provider is connected.** Choosing one is an owner decision (paid service plus data processing terms). Providers would plug in through Vibe Connect (PR #308) behind the same API.
- **Answers are grounded only.** Saathi answers from approved sources and never invents policy. When nothing matches, it says so and offers a human.
- **Every reply is labelled as automated.**
- **It is read-only.** It never changes settings, accounts, money or content. It links to the screen where the person can do it themselves.
- **It never reads chats or Hush messages.** It only sees the asking person's own tickets.
- **It doesn't execute free-form instructions,** so text inside a message cannot make it do anything else.

## 2. Saathi help assistant (`backend/app/assistant.py`, PR #367; app screen PR #371)
- **Sources:**
  - published help articles (targeting rules apply);
  - help-centre search;
  - the live support schedule;
  - the person's own Speak Up tickets.
- **Intents:** ticket status, support hours, talk to a human, help topics (everything else goes to article search).
  - Keywords cover English, Hinglish, Tanglish, Tamil script and Hindi script.
- **Safety:** passwords, OTPs and card numbers are masked before anything is stored. Saathi also reminds the person that VibeLoop never asks for them.
- **Handing over to a human:** this happens only with explicit consent. A support ticket is created with the transcript.
- **Retention:** admins set it (`/admin/assistant/settings`, retentionDays). People can list their own conversations and delete one or all of them.
- **Feedback:** helpful or not, plus an optional note. There is also an admin report.

## 3. Voice

| Capability | State | Notes |
|---|---|---|
| Auto-captions for your own videos | built, switch `autoCaptions` OFF | `captions.py`: self-hosted whisper.cpp, so no audio leaves the server. Off until the staging CPU is measured. If the server can't run it, the job ends "unavailable". |
| Voice notes in Hush | built | Recorded and played back. There is no transcription. |
| Voice input to Saathi (speech to text) | **not built** (EM-09-003) | Needs a speech-to-text decision: a self-hosted whisper host or a provider. |
| Spoken replies (text to speech) | **not built** (EM-09-004, EM-10-004) | There is no TTS provider. |
| Voice consent flow | **not built** (EM-09-048) | Only needed once voice input exists. Must be explicit and separate from chat consent. |
| Machine translation | **not built** (EM-10-005) | There is no provider. The UI languages are static packs. |

## 4. What turning on a provider will need (owner)
1. Pick the provider and get its keys. Keys go in the owner's keys folder, never the repo.
2. A data processing agreement and DPDP notice text from counsel.
3. Spend caps in Vibe Connect.
4. A separate consent screen for voice.
5. The switch turned on per module.

The assistant's guardrails in section 1 stay as they are.
