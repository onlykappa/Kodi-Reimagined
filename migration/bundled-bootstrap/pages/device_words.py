"""The device a message names: 'this PC' on Windows, 'this iPhone' or 'this phone' (the word the page already used) everywhere else."""
import os

from reimagined_words import t


# The words about saving on the device itself, as the phone says them (Sir, 2026-12-28: "Where downloads are stored", This iPhone). The key is what Windows says.
PHONE = {
    'This PC': 'This iPhone',
    'Saving to This PC': 'Saving to This iPhone',
    'Saved to this PC': 'Saved to this iPhone',
    'Saved on this PC \u00b7 %.1f GB': 'Saved on this iPhone \u00b7 %.1f GB',
    'Saved on this PC \u00b7 %d MB': 'Saved on this iPhone \u00b7 %d MB',
    "Couldn't save to this PC": "Couldn't save to this iPhone",
    'Already on this PC': 'Already on this iPhone',
    'Not enough free space on this PC.': 'Not enough free space on this iPhone.',
    'Waiting to save to This PC': 'Waiting to save to This iPhone',
    'This PC \u00b7 %s at %d%%': 'This iPhone \u00b7 %s at %d%%',
    'Download it to This PC as well?': 'Download it to This iPhone as well?',
    'Download to This PC': 'Download to This iPhone',
    'No repository on this PC is called \u201c%s\u201d. To look for an add-on, use Search add-ons on the Add-ons page.': 'No repository on this iPhone is called \u201c%s\u201d. To look for an add-on, use Search on the Add-ons page.',
    # the Providers pages (iPhone and Android share them)
    'refused this PC': 'refused this phone',
    'Refused this PC': 'Refused this phone',
    'Asked this PC to wait until %s': 'Asked this phone to wait until %s',
    '%s asked this PC to wait. It can be checked again at %s.': '%s asked this phone to wait. It can be checked again at %s.',
    '%s refused this PC. This often happens when a VPN is on, or when a site limits how often it can be asked. Try Check again, try Repair, or turn it off.': '%s refused this phone. This often happens when a VPN is on, or when a site limits how often it can be asked. Try Check again, try Repair, or turn it off.',
    # Saved links and Free hosted files
    'Your saved links are still on this PC. Kodi tries again in about 5 minutes, or press Try again.': 'Your saved links are still on this phone. Kodi tries again in about 5 minutes, or press Try again.',
    'Your saved links are still on this PC. Press Try again.': 'Your saved links are still on this phone. Press Try again.',
    '%s listed a file, but the place that holds the file said no. This often passes, or it is a limit on this PC. Try Check again later, or turn it off. Nothing is wrong on your side.': '%s listed a file, but the place that holds the file said no. This often passes, or it is a limit on this phone. Try Check again later, or turn it off. Nothing is wrong on your side.',
}


def here(english):
    """The English of a This PC message as this device says it; pass it to t()."""
    return english if os.name == 'nt' else PHONE.get(english, english)


def this_device(phone='iPhone'):
    return t('this PC') if os.name == 'nt' else 'this ' + phone
