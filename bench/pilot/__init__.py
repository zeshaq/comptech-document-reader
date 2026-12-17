"""Offline evaluation of independently labelled, positioned printed pages."""
from .schema import roster_digest
from .score import evaluate

__all__ = ["evaluate", "roster_digest"]
