"""Compatibility imports for the original storage module."""

from workflow_kit.persistence import storage
from workflow_kit.state import models

ROOT_ENV = storage.ROOT_ENV
MAX_STATE_BYTES = storage.MAX_STATE_BYTES
MAX_BATCH_SIZE = storage.MAX_BATCH_SIZE
Update = storage.Update
CommitResult = storage.CommitResult
AggregateSizeRejectedError = storage.AggregateSizeRejectedError
ManifestRejectedError = models.ManifestRejectedError
default_root = storage.default_root
read_json = storage.read_json
RunState = models.RunState
StateStore = storage.StateStore
StateWriter = storage.StateWriter
