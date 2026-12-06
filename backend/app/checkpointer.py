"""Checkpointer LangGraph base sur SQLAlchemy (PostgreSQL en prod, SQLite en tests)."""
import base64
import json
import random
from collections.abc import AsyncIterator, Iterator, Sequence
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    WRITES_IDX_MAP,
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    SerializerProtocol,
    get_checkpoint_id,
    get_checkpoint_metadata,
)
from sqlalchemy import delete, select

from app.database import SessionLocal
from app.models import WorkflowCheckpoint


def _encode_typed(val: tuple[str, bytes]) -> list[str]:
    t, data = val
    return [t, base64.b64encode(data).decode("ascii")]


def _decode_typed(pair: list[str]) -> tuple[str, bytes]:
    t, b64 = pair
    return (t, base64.b64decode(b64.encode("ascii")))


class SQLAlchemyCheckpointer(BaseCheckpointSaver[str]):
    """Persiste les etats et interruptions LangGraph dans la table workflow_checkpoints."""

    def __init__(
        self,
        session_factory=SessionLocal,
        *,
        serde: SerializerProtocol | None = None,
    ) -> None:
        super().__init__(serde=serde)
        self.session_factory = session_factory

    def _row_to_tuple(self, row: WorkflowCheckpoint) -> CheckpointTuple:
        checkpoint: Checkpoint = self.serde.loads_typed(
            (row.checkpoint_type, base64.b64decode(row.checkpoint_data.encode("ascii")))
        )
        metadata: CheckpointMetadata = self.serde.loads_typed(
            _decode_typed(json.loads(row.metadata_data))
        )
        raw_writes = json.loads(row.writes_data or "[]")
        pending_writes = [
            (task_id, channel, self.serde.loads_typed(_decode_typed(typed_val)))
            for task_id, channel, typed_val in raw_writes
        ]
        parent_config = (
            {
                "configurable": {
                    "thread_id": row.thread_id,
                    "checkpoint_ns": row.checkpoint_ns,
                    "checkpoint_id": row.parent_checkpoint_id,
                }
            }
            if row.parent_checkpoint_id
            else None
        )
        return CheckpointTuple(
            config={
                "configurable": {
                    "thread_id": row.thread_id,
                    "checkpoint_ns": row.checkpoint_ns,
                    "checkpoint_id": row.checkpoint_id,
                }
            },
            checkpoint=checkpoint,
            metadata=metadata,
            parent_config=parent_config,
            pending_writes=pending_writes,
        )

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        thread_id: str = config["configurable"]["thread_id"]
        checkpoint_ns: str = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = get_checkpoint_id(config)

        with self.session_factory() as db:
            stmt = select(WorkflowCheckpoint).where(
                WorkflowCheckpoint.thread_id == thread_id,
                WorkflowCheckpoint.checkpoint_ns == checkpoint_ns,
            )
            if checkpoint_id:
                stmt = stmt.where(WorkflowCheckpoint.checkpoint_id == checkpoint_id)
            else:
                stmt = stmt.order_by(WorkflowCheckpoint.checkpoint_id.desc())
            row = db.scalars(stmt).first()
            return self._row_to_tuple(row) if row else None

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        with self.session_factory() as db:
            stmt = select(WorkflowCheckpoint)
            if config:
                stmt = stmt.where(
                    WorkflowCheckpoint.thread_id == config["configurable"]["thread_id"]
                )
                if "checkpoint_ns" in config["configurable"]:
                    stmt = stmt.where(
                        WorkflowCheckpoint.checkpoint_ns == config["configurable"]["checkpoint_ns"]
                    )
                if cid := get_checkpoint_id(config):
                    stmt = stmt.where(WorkflowCheckpoint.checkpoint_id == cid)

            if before and (before_id := get_checkpoint_id(before)):
                stmt = stmt.where(WorkflowCheckpoint.checkpoint_id < before_id)

            stmt = stmt.order_by(WorkflowCheckpoint.checkpoint_id.desc())
            rows = db.scalars(stmt).all()

        count = 0
        for row in rows:
            tup = self._row_to_tuple(row)
            if filter and not all(tup.metadata.get(k) == v for k, v in filter.items()):
                continue
            yield tup
            count += 1
            if limit is not None and count >= limit:
                break

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        parent_id = config["configurable"].get("checkpoint_id")

        c_type, c_bytes = self.serde.dumps_typed(checkpoint)
        meta_typed = self.serde.dumps_typed(get_checkpoint_metadata(config, metadata))

        with self.session_factory() as db:
            existing = db.scalar(
                select(WorkflowCheckpoint).where(
                    WorkflowCheckpoint.thread_id == thread_id,
                    WorkflowCheckpoint.checkpoint_ns == checkpoint_ns,
                    WorkflowCheckpoint.checkpoint_id == checkpoint["id"],
                )
            )
            if existing:
                existing.checkpoint_type = c_type
                existing.checkpoint_data = base64.b64encode(c_bytes).decode("ascii")
                existing.metadata_data = json.dumps(_encode_typed(meta_typed))
                existing.parent_checkpoint_id = parent_id
            else:
                db.add(
                    WorkflowCheckpoint(
                        thread_id=thread_id,
                        checkpoint_ns=checkpoint_ns,
                        checkpoint_id=checkpoint["id"],
                        parent_checkpoint_id=parent_id,
                        checkpoint_type=c_type,
                        checkpoint_data=base64.b64encode(c_bytes).decode("ascii"),
                        metadata_data=json.dumps(_encode_typed(meta_typed)),
                        writes_data="[]",
                    )
                )
            db.commit()

        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint["id"],
            }
        }

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = config["configurable"]["checkpoint_id"]

        with self.session_factory() as db:
            row = db.scalar(
                select(WorkflowCheckpoint).where(
                    WorkflowCheckpoint.thread_id == thread_id,
                    WorkflowCheckpoint.checkpoint_ns == checkpoint_ns,
                    WorkflowCheckpoint.checkpoint_id == checkpoint_id,
                )
            )
            if not row:
                return
            current_writes = json.loads(row.writes_data or "[]")
            existing_keys = {(w[0], WRITES_IDX_MAP.get(w[1], idx)) for idx, w in enumerate(current_writes)}
            for idx, (channel, val) in enumerate(writes):
                w_idx = WRITES_IDX_MAP.get(channel, idx)
                if w_idx >= 0 and (task_id, w_idx) in existing_keys:
                    continue
                current_writes.append([task_id, channel, _encode_typed(self.serde.dumps_typed(val))])
            row.writes_data = json.dumps(current_writes)
            db.commit()

    def delete_thread(self, thread_id: str) -> None:
        with self.session_factory() as db:
            db.execute(delete(WorkflowCheckpoint).where(WorkflowCheckpoint.thread_id == thread_id))
            db.commit()

    def get_next_version(self, current: str | None, channel: None) -> str:
        if current is None:
            current_v = 0
        elif isinstance(current, int):
            current_v = current
        else:
            current_v = int(current.split(".")[0])
        next_v = current_v + 1
        next_h = random.random()
        return f"{next_v:032}.{next_h:016}"

    async def aget_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        return self.get_tuple(config)

    async def alist(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> AsyncIterator[CheckpointTuple]:
        for item in self.list(config, filter=filter, before=before, limit=limit):
            yield item

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        return self.put(config, checkpoint, metadata, new_versions)

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        return self.put_writes(config, writes, task_id, task_path)

    async def adelete_thread(self, thread_id: str) -> None:
        return self.delete_thread(thread_id)
