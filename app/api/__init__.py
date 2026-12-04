from fastapi import APIRouter

from app.api import catalog, paddlers, races

router = APIRouter()
router.include_router(catalog.router)
router.include_router(paddlers.router)
router.include_router(races.router)


@router.get("/")
def root():
    return {
        "module": "sport-canoeing",
        "message": "API del módulo canotaje C1 200 m (ICF)",
        "endpoints": [
            "/suite-events",
            "/categories",
            "/regulations",
            "/result-types",
            "/paddlers",
            "/races",
            "/races/{id}/entries",
            "/races/{id}/entries/{entry_id}/splits",
        ],
    }
