"""The device a message names: 'this PC' on Windows, 'this iPhone' or 'this phone' (the word the page already used) everywhere else."""
import os

from reimagined_words import t


def this_device(phone='iPhone'):
    return t('this PC') if os.name == 'nt' else 'this ' + phone
