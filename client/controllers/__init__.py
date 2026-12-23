"""Контроллеры клиентского приложения."""

from client.controllers.auth_controller import AuthController
from client.controllers.catalog_controller import CatalogController

__all__ = [
    "AuthController",
    "CatalogController",
]