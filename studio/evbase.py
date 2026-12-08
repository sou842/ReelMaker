# -*- coding: utf-8 -*-
"""base class of every story event"""


class Ev:
    """one event. Subclasses override any of: back(cv,t) front(cv,t) bright(cv,t) top(cv,t) lights(t) shake(t) sounds() dips()"""
    times = ()          # names of time attributes to resolve

    def resolve(self, T, where):
        for a in self.times:
            setattr(self, a, T(getattr(self, a), "(%s)" % type(self).__name__.lower()))

    def back(self, cv, t): pass
    def front(self, cv, t): pass
    def bright(self, cv, t): pass
    def top(self, cv, t): pass
    def lights(self, t): return []
    def shake(self, t): return 0.0
    def sounds(self): return []      # [(local time, array, gain)]
    def dips(self): return []        # local times where the music dips
