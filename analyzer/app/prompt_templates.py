def load_template(path):
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()

def build_prompt_from_template(template, question, hits):
    prompt = template.replace('{{LOG_CONTENT}}', '\n\n'.join([h['text'] for h in hits]))
    prompt = prompt + '\n\nQuestion: ' + question + '\n\nReturn JSON only.'
    return prompt

