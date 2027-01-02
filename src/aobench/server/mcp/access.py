"""Translate verified institutional group memberships to evaluation grants."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Annotated

from pydantic import StringConstraints, TypeAdapter, ValidationError

from aobench.schemas.task import Role
from aobench.service import BenchmarkService, RoleForbidden

Group = Annotated[str, StringConstraints(pattern=r"\S")]
_mapping = TypeAdapter(dict[Group, list[Role]])


@dataclass(frozen=True)
class EvaluationAccess:
    service: BenchmarkService
    groups: dict[str, list[Role]]
    claim: str

    @classmethod
    def from_env(cls, service: BenchmarkService) -> EvaluationAccess:
        claim = os.getenv("AOBENCH_MCP_GROUP_CLAIM", "groups").strip()
        if not claim:
            raise RuntimeError("Set AOBENCH_MCP_GROUP_CLAIM to a nonempty claim name.")
        try:
            groups = _mapping.validate_json(os.getenv("AOBENCH_MCP_GROUP_ROLES", "{}"))
        except ValidationError:
            raise RuntimeError(
                "Set AOBENCH_MCP_GROUP_ROLES to a JSON object mapping groups to lists of AOBench roles."
            ) from None
        return cls(service, groups, claim)

    def _grants(self) -> set[Role]:
        from fastmcp.server.dependencies import get_access_token

        token = get_access_token()
        memberships = token.claims.get(self.claim) if token else None
        if isinstance(memberships, str):
            memberships = [memberships]
        if not isinstance(memberships, list) or not all(isinstance(g, str) for g in memberships):
            return set()
        return {role for group in memberships for role in self.groups.get(group, [])}

    def _check(self, task_ids: set[str], grants: set[Role]) -> dict[str, str]:
        if grants and task_ids:
            # Resolve every task from the current catalog, including multi-task reports.
            allowed = {
                t.task_id: t.role
                for t in self.service.list_tasks()
                if t.task_id in task_ids and t.role is not None and t.role in grants
            }
            if task_ids == allowed.keys():
                return allowed
        raise RoleForbidden("A group grant is required for each task's evaluation role.")

    def require(self, task_id: str) -> str:
        return self._check({task_id}, self._grants())[task_id]

    def require_run(self, run_id: str) -> set[str]:
        grants = self._grants()
        if not grants:
            raise RoleForbidden("A group grant is required to read a run.")
        task_ids = {r.task_id for r in self.service.get_run(run_id).results}
        self._check(task_ids, grants)
        return task_ids
