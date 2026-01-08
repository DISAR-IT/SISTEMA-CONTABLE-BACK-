from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple, Type

from pydantic import BaseModel, create_model


_CACHE: Dict[Tuple[str, str], Type[BaseModel]] = {}


def _type_key(t: Any) -> str:
    """Clave estable para cachear (incluye módulo si existe)."""
    mod = getattr(t, "__module__", "") or ""
    qual = getattr(t, "__qualname__", None) or getattr(t, "__name__", None)
    if qual:
        return f"{mod}.{qual}"
    return f"{mod}.{repr(t)}"


def _safe_name(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s or "Type"


def _model_name(prefix: str, t: Any) -> str:
    base = getattr(t, "__name__", None) or getattr(t, "__qualname__", None) or _safe_name(repr(t))
    return _safe_name(f"{base}_{prefix}")


def make_list_response_model(item_model: Any, name: Optional[str] = None) -> Type[BaseModel]:
    """Modelo Pydantic CONCRETO (no genérico) con la estructura de ListResponse[T]."""
    model_name = name or _model_name("ListResponse", item_model)
    key = ("list", _type_key(item_model))
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    model = create_model(  # type: ignore[call-overload]
        model_name,
        success=(bool, True),
        message=(str, "Operación exitosa"),
        data=(List[item_model], ...),
        total=(int, ...),
        page=(int, ...),
        size=(int, ...),
        pages=(int, ...),
        __base__=BaseModel,
    )
    _CACHE[key] = model
    return model


def make_data_response_model(item_model: Any, name: Optional[str] = None) -> Type[BaseModel]:
    """Modelo Pydantic CONCRETO (no genérico) con la estructura de DataResponse[T]."""
    model_name = name or _model_name("DataResponse", item_model)
    key = ("data", _type_key(item_model))
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    model = create_model(  # type: ignore[call-overload]
        model_name,
        success=(bool, True),
        message=(str, "Operación exitosa"),
        data=(Optional[item_model], None),
        __base__=BaseModel,
    )
    _CACHE[key] = model
    return model


# Helpers cortos para usar directamente en decorators:
def LR(item_model: Any) -> Type[BaseModel]:
    """List Response (concreto): reemplazo de ListResponse[T] en response_model."""
    return make_list_response_model(item_model)


def DR(item_model: Any) -> Type[BaseModel]:
    """Data Response (concreto): reemplazo de DataResponse[T] en response_model."""
    return make_data_response_model(item_model)

