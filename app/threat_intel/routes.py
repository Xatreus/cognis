"""HTTP routes for free dependency vulnerability intelligence."""

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.threat_intel.inventory import assess_inventory

router = APIRouter(prefix="/threat-intel", tags=["threat-intelligence"])


class DependencyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200, pattern=r"^[A-Za-z0-9@._+/-]+$")
    ecosystem: str = Field(min_length=1, max_length=40)
    version: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9][A-Za-z0-9._+!-]*$")

    @field_validator("ecosystem")
    @classmethod
    def supported_ecosystem(cls, value: str) -> str:
        supported = {
            "PyPI",
            "npm",
            "Go",
            "Maven",
            "NuGet",
            "RubyGems",
            "crates.io",
            "Packagist",
            "Hex",
        }
        if value not in supported:
            raise ValueError(f"ecosystem must be one of: {', '.join(sorted(supported))}")
        return value


class DependencyScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dependencies: list[DependencyInput] = Field(min_length=1, max_length=20)


@router.post("/scan", summary="Scan package versions against OSV, CISA KEV and FIRST EPSS")
async def dependency_scan(request: DependencyScanRequest, http: Request):
    from app.config import mode

    return await assess_inventory(
        [d.model_dump() for d in request.dependencies],
        http.app.state.provider_client,
        mode() == "free_ai",
    )
