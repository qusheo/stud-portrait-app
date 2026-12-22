"""Клиент для Python 3.6 внутри контейнера inemo/isanlp. На хосте IsaNLP не нужен."""
import json
from pathlib import Path
import sys
from time import perf_counter


BATCH_SIZE = 24


def parse_text(text, data, tags, tree, seconds, semantics):
    result = {"text": text, "tokens": [], "edges": [], "seconds": seconds}
    step = "syntax"
    try:
        for i, sentence in enumerate(data["sentences"]):
            offset = sentence.begin
            tokens = data["tokens"][offset:sentence.end]
            if not len(tokens) == len(tree[i]) == len(tags["postag"][i]) == len(data["lemma"][i]):
                raise ValueError("token count")
            for token, link, pos, features in zip(tokens, tree[i], tags["postag"][i], tags["morph"][i]):
                head = offset + link.parent if link.parent >= 0 else -1
                result["tokens"].append([token.begin, token.end, head, link.link_name, pos,
                                         features.get("Voice"), features.get("Case")])
        step = "srl"
        started = perf_counter()
        for i, sentence in enumerate(data["sentences"]):
            offset = sentence.begin
            # FrameBank возвращает локальные индексы. Одно предложение на запрос.
            frames = semantics(data["tokens"][offset:sentence.end], [tags["postag"][i]],
                               [tags["morph"][i]], [data["lemma"][i]], [tree[i]])
            for event in frames["srl"][0]:
                for arg in event.args:
                    result["edges"].append([offset + event.pred[0], offset + arg.begin, arg.tag])
        result["seconds"][step] = perf_counter() - started
    except Exception as exc:
        result["error"] = [step, type(exc).__name__, str(exc)[:240]]
        result["edges"] = []
        if step != "srl":
            result["tokens"] = []
    return result


def parse_batch(texts, morphology, converter, syntax, semantics):
    from isanlp.annotation import Sentence

    tokens, sentences, items = [], [], []
    step = "morphology"
    try:
        for text in texts:
            started = perf_counter()
            data = morphology(text)
            tags = converter(data["postag"])
            if not data["sentences"]:
                raise ValueError("empty sentence list")
            start = len(sentences)
            for s in data["sentences"]:
                sentences.append(Sentence(s.begin + len(tokens), s.end + len(tokens)))
            tokens.extend(data["tokens"])
            items.append((text, data, tags, start, len(sentences), perf_counter() - started))
        step = "syntax"
        started = perf_counter()
        tree = syntax(tokens, sentences)["syntax_dep_tree"]
        elapsed = (perf_counter() - started) / len(texts)
        if len(tree) != len(sentences):
            raise ValueError("sentence count")
    except Exception as exc:
        # Изолируем повреждённый текст, не теряя остальные записи.
        if len(texts) == 1:
            yield {"text": texts[0], "tokens": [], "edges": [], "seconds": {},
                   "error": [step, type(exc).__name__, str(exc)[:240]]}
        else:
            mid = len(texts) // 2
            for part in (texts[:mid], texts[mid:]):
                yield from parse_batch(part, morphology, converter, syntax, semantics)
        return
    for text, data, tags, start, end, duration in items:
        seconds = {"morphology": duration, "syntax": elapsed}
        yield parse_text(text, data, tags, tree[start:end], seconds, semantics)


def main(source, destination):
    from isanlp.processor_remote import ProcessorRemote
    from isanlp.processor_syntaxnet_remote import ProcessorSyntaxNetRemote
    from isanlp.ru.converter_mystem_to_ud import ConverterMystemToUd

    components = (ProcessorRemote("localhost", 3333, "default"), ConverterMystemToUd(),
                  ProcessorSyntaxNetRemote("sp-srl-syntax", 9999), ProcessorRemote("sp-srl-framebank", 3333, "default"))
    texts = json.loads(Path(source).read_text(encoding="utf-8"))
    errors = 0
    with Path(destination).open("x", encoding="utf-8") as output:
        batches = (texts[j:j+BATCH_SIZE] for j in range(0, len(texts), BATCH_SIZE))
        records = (item for batch in batches for item in parse_batch(batch, *components))
        for i, record in enumerate(records, 1):
            errors += int("error" in record)
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
            if i == 1 or i % 100 == 0 or i == len(texts):
                output.flush()
                print(i, "errors", errors, flush=True)
            if i >= 10 and errors == i:
                raise RuntimeError(record["error"])


if __name__ == "__main__":
    main(*sys.argv[1:])
