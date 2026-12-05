"""HTTP routes for free dependency vulnerability intelligence."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.threat_intel.service import ThreatIntelProviderError, scan_dependencies

router = APIRouter(prefix="/threat-intel", tags=["threat-intelligence"])

class DependencyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200, pattern=r"^[A-Za-z0-9@._+/-]+$")
    ecosystem: str = Field(min_length=1, max_length=40)
    version: str = Field(min_length=1, max_length=100)

    @field_validator("ecosystem")
    @classmethod
    def supported_ecosystem(cls, value: str) -> str:
        supported = {"PyPI", "npm", "Go", "Maven", "NuGet", "RubyGems", "crates.io", "Packagist", "Hex"}
        if value not in supported:
            raise ValueError(f"ecosystem must be one of: {', '.join(sorted(supported))}")
        return value

class DependencyScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dependencies: list[DependencyInput] = Field(min_length=1, max_length=100)

@router.post("/scan", summary="Scan package versions against OSV, CISA KEV and FIRST EPSS")
async def dependency_scan(request: DependencyScanRequest):
    try:
        return await scan_dependencies([item.model_dump() for item in request.dependencies])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ThreatIntelProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
