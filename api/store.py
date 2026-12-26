"""Conversations in memory. They end after 60 quiet minutes, or when the server restarts."""
import secrets
import threading
import time
from collections import OrderedDict, deque

from api.call import Call

QUIET = 60 * 60
PER_HOUR = 100    # new sessions from one address; a judging team may share one
MOST = 1_000      # sessions held at once; the longest unused one goes first
AI_TURNS = 25     # replies sent to Sarvam in one session. After that people press buttons
CLIPS = 60        # recordings heard in one session. A spoken "haan" is not an AI turn, but it still costs money
NOTICES = 2       # uploaded notices read in one session
SOUNDS = 40       # different sentences one session may have spoken; a full demo needs about 15. After that, text only


class TooMany(RuntimeError):
    pass


class Session:
    def __init__(self, start):
        self.id, self.call, self.lock = secrets.token_urlsafe(18), Call(start), threading.Lock()
        self.pages = OrderedDict()  # turn_id -> the page it produced
        self.sounds = set()
        self.ai_turns, self.clips, self.notices, self.used = 0, 0, 0, time.monotonic()

    def remember(self, turn_id, page):
        self.pages[turn_id] = page
        if len(self.pages) > 40:
            self.pages.popitem(last=False)


class Store:
    def __init__(self):
        self.lock, self.sessions, self.visits = threading.Lock(), OrderedDict(), {}

    def create(self, start, visitor):
        now = time.monotonic()
        with self.lock:
            self.visits = {v: d for v, d in self.visits.items() if d[-1] > now - 3600}
            mine = self.visits.get(visitor, deque())
            while mine and mine[0] <= now - 3600:
                mine.popleft()
            if len(mine) >= PER_HOUR:
                raise TooMany
            mine.append(now)
            self.visits[visitor] = mine
        s = Session(start)
        with self.lock:
            self._sweep(now)
            while len(self.sessions) >= MOST:
                self.sessions.popitem(last=False)
            self.sessions[s.id] = s
        return s

    def get(self, sid):
        now = time.monotonic()
        with self.lock:
            self._sweep(now)
            s = self.sessions.get(sid)
            if s:
                s.used = now
                self.sessions.move_to_end(sid)
            return s

    def _sweep(self, now):
        while self.sessions and next(iter(self.sessions.values())).used < now - QUIET:
            self.sessions.popitem(last=False)
