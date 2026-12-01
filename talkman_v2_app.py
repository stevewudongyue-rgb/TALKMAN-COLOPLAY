"""Separate V2 preview entry point; never use V1 user data/update channel."""
import os
import sys
os.environ['TALKMAN_V2'] = '1'
from talkman_app import TalkManApp

if __name__ == '__main__':
    if '--self-check' in sys.argv:
        from talkman_v2_check import check
        raise SystemExit(check(sys.argv[sys.argv.index('--self-check')+1]))
    TalkManApp().mainloop()
