# LearnLoop · Growth Flywheel

[中文](README.md) · [Protocol](docs/data-model.md) · [Acceptance](docs/acceptance.md) · [Contributing](CONTRIBUTING.md)

Start with “Help me identify constellations in ten minutes a day. Give me one exercise I can check myself.” The default `general` profile loads no specialist library. Explicitly select `programming` or `software-interview` to use a domain pack.

## Choose a starting point

|Scenario|Use it for|First exercise|
|---|---|---|
|[General](domains/general/DOMAIN.md) (default)|Any goal, including photography, language practice and exams|Try one problem, compare with a source, then vary one condition|
|[Programming](domains/programming/knowledge.md)|A language, framework or small project|Define inputs and outputs, run a minimal example and test edge cases|
|[Software interviews](domains/software-interview/knowledge.md)|Job requirements, project decisions and mock interviews|Support one job requirement with evidence and explain a trade-off|

Six reusable methods cover concepts, practice, projects, language, exams and careers. These are design references for combining exercises. The three options above are the selectable scenarios. The host can supplement user-provided resources with public searches. Offline use starts with a practice framework.

Ask for today's minimum task, record partial progress, then resume a quiz in another session using the same workspace and goal. Open the global dashboard to allocate time across goals.

## Install and run

Use Python 3.9+ with sqlite3. Run the CLI from the source root or the installed `learn-loop/` directory. Build with `python3 -m scripts.package` from source. Extract all twelve sibling folders from `dist/learn-loop.zip` into your personal skills directory, for example `~/.agents/skills/` for Codex or `~/.claude/skills/` for Claude Code. Restart the host. Reinstall the full bundle if the shared protocol is missing.

Choose a new private writable workspace outside the installation.

```sh
W="$HOME/.learnloop/star-demo"
python3 -m scripts.cli --workspace "$W" init
python3 -m scripts.cli --workspace "$W" overview
python3 -m scripts.cli --workspace "$W" serve
```

Open the printed loopback URL or ask onboarding to create a goal in that workspace. Use overview to find its ID. Replace GOAL_ID below.

```sh
python3 -m scripts.cli --workspace "$W" --goal GOAL_ID state
python3 -m scripts.cli --workspace "$W" --goal GOAL_ID report
```

Use `learn-loop` to resume or combine requests. Direct entries use the `learn-loop-` prefix with onboarding, goals, knowledge, resources, planning, daily, assessment, review, growth, dashboard or automation. Each goal has its own revision. Specify a goal when the host cannot resolve one. Check account, device and workspace separately on each host. Use text and manual runs if voice or scheduling is unavailable. Scheduling requires explicit consent. The CLI runs locally. Host conversations may use external services, so keep private material out of prompts.

## Personalize a route

The host can submit an individualized outline based on the learner’s goals, experience and permitted sources. Local setup uses keyword matches from the title and directions. Run `python3 -m scripts.cli scenes` to inspect available topics. Add knowledge.md and resources.md under knowledge-packs/your-topic for a new technology. Use a scenario for a distinct teaching method.

## Share a learning method

Copy domains/_template to domains/your-topic and fill in the five Markdown files. Run `python3 -m scripts.cli scenes` and refresh the onboarding page. Packaging automatically includes valid packs. Keep private material out of them. Use the general scenario for a one-off goal. For a reusable pack, follow the [worked example](CONTRIBUTING.md) and [architecture guide](docs/data-model.md). Keep personal variants on your own branch. Submit broadly useful packs for review against the default branch. Never include learner data or private resources.
