"""Timer logic only. No Anki or Qt imports, so it can be tested on its own."""

import math
import time

WORK = "work"
BREAK = "break"
DONE = "done"


class Session:
    """Alternates work and break for a number of rounds, then is done."""

    def __init__(self, work_seconds, break_seconds, rounds, clock=time.monotonic):
        self.durations = {WORK: work_seconds, BREAK: break_seconds}
        self.rounds = rounds
        self.round = 1
        self.phase = WORK
        self._clock = clock
        self._deadline = clock() + work_seconds
        self._paused_left = None

    @property
    def paused(self):
        return self._paused_left is not None

    def seconds_left(self):
        if self.phase == DONE:
            return 0
        if self.paused:
            left = self._paused_left
        else:
            left = self._deadline - self._clock()
        return max(0, math.ceil(left))

    def pause(self):
        if self.phase != DONE and not self.paused:
            self._paused_left = self._deadline - self._clock()

    def resume(self):
        if self.paused:
            self._deadline = self._clock() + self._paused_left
            self._paused_left = None

    def tick(self):
        """Move to the next phase if this one has ended. True if it changed."""
        if self.phase == DONE or self.paused or self._clock() < self._deadline:
            return False

        if self.phase == WORK:
            self.phase = BREAK
        elif self.round < self.rounds:
            self.phase = WORK
            self.round += 1
        else:
            self.phase = DONE
            return True

        # Count from now, so a late tick never shortens the next phase.
        self._deadline = self._clock() + self.durations[self.phase]
        return True
