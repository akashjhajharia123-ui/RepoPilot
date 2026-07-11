import textwrap
import collectionsx  # typo: should be `collections`


def word_counts(text):
    counter = collectionsx.Counter(text.split())
    return dict(counter)


def wrap_text(text, width=40):
    return textwrap.fill(text, width=width)
