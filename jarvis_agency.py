"""Two ways to use more than one AI answer: god mode and agency mode.

Both use only the provider you chose. With a local model, nothing leaves the computer.
"""

import concurrent.futures
import re

from jarvis_core import AIError, ask, is_cloud_model, local_models, nvidia_models, SYSTEM_PROMPT

MAX_MODELS = 3

DEPARTMENTS = [
    ("Research & Planning",
     "You are the lead researcher. Outline a plan and the key requirements for this request. Be concise."),
    ("Engineering & Execution",
     "You are the lead engineer. Give the technical solution, code or direct answer for this request."),
    ("Quality Assurance",
     "You are the QA reviewer. List the edge cases, risks and improvements to consider for this request."),
]


def _god(text):
    print(f"\033[1;35m[GOD MODE]\033[0m {text}")


def _agency(text):
    print(f"\033[1;33m[AGENCY]\033[0m {text}")


def pick_competitors(config):
    """Chooses up to three (model, temperature) pairs from the chosen provider."""
    provider, chosen = config["provider"], config["model"]
    if provider == "nvidia":
        available = nvidia_models()
    else:
        available = [m for m in local_models(config) if not is_cloud_model(m)]
    models = [chosen] + [m for m in available if m != chosen]
    models = models[:MAX_MODELS]
    if len(models) == 1:
        # Only one model: compare a careful answer with a more creative one.
        return [(chosen, 0.2), (chosen, 0.9)]
    return [(model, None) for model in models]


def pick_number(text, count):
    """Reads the judge's choice. Returns an index, or 0 when it is unclear."""
    match = re.search(r"\d+", text)
    number = int(match.group()) if match else 1
    return number - 1 if 1 <= number <= count else 0


def god_mode_generate(prompt, system_prompt=SYSTEM_PROMPT, config=None):
    """Asks several models and returns the answer a judge likes best."""
    competitors = pick_competitors(config)
    _god(f"Asking {len(competitors)} times: " + ", ".join(m for m, _ in competitors))

    answers, errors = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(competitors)) as pool:
        jobs = {pool.submit(ask, prompt, config, system_prompt, None, model, temperature): model
                for model, temperature in competitors}
        for job in concurrent.futures.as_completed(jobs):
            model = jobs[job]
            try:
                answers.append((model, job.result()))
                _god(f"\033[1;36m{model}\033[0m answered.")
            except AIError as err:
                errors.append(err)
                _god(f"\033[1;36m{model}\033[0m failed: {err}")

    if not answers:
        raise errors[0]
    if len(answers) == 1:
        return answers[0][1]

    _god("Choosing the best answer...")
    question = f"A user asked:\n{prompt}\n\n"
    for number, (_, answer) in enumerate(answers, 1):
        question += f"--- ANSWER {number} ---\n{answer}\n\n"
    question += ("Which answer is the most accurate, complete and helpful? "
                 f"Reply with its number only (1 to {len(answers)}).")
    try:
        choice = pick_number(ask(question, config, "You are an impartial judge.", temperature=0), len(answers))
    except AIError:
        choice = 0
    model, answer = answers[choice]
    _god(f"Chosen: \033[1;36m{model}\033[0m")
    return answer


def agency_workflow(prompt, system_prompt=SYSTEM_PROMPT, config=None):
    """Lets three roles work on a task, then joins their reports."""
    _agency("Assembling the departments...")
    reports, errors = {}, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(DEPARTMENTS)) as pool:
        jobs = {pool.submit(ask, prompt, config, role): name for name, role in DEPARTMENTS}
        for job in concurrent.futures.as_completed(jobs):
            name = jobs[job]
            try:
                reports[name] = job.result()
                _agency(f"\033[1;36m{name}\033[0m reported in.")
            except AIError as err:
                errors.append(err)
                _agency(f"\033[1;36m{name}\033[0m failed: {err}")

    if not reports:
        raise errors[0]

    _agency("Writing the final report...")
    text = f"The user asked: {prompt}\n\nHere are the department reports:\n\n"
    for name, _ in DEPARTMENTS:
        if name in reports:
            text += f"--- {name} ---\n{reports[name]}\n\n"
    text += "Combine these reports into one clear and complete answer for the user."
    return ask(text, config, system_prompt)
