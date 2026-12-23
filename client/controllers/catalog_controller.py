"""Контроллер загрузки каталога помещений."""

from typing import Any

from PySide6.QtCore import QObject, QThread, Signal

from client.network import (
    TCPClient,
    NetworkError,
    ServerResponseError,
)


class CatalogWorker(QThread):
    """Загружает категории и помещения в отдельном потоке."""

    succeeded = Signal(dict, list)
    failed = Signal(str)

    def run(self) -> None:
        try:
            with TCPClient() as client:
                categories_result = client.send_request(
                    "list_categories"
                )

                rooms_result = client.send_request(
                    "list_rooms",
                    {"is_active": True},
                )

            categories = categories_result.get("categories")
            rooms = rooms_result.get("rooms")

            if not isinstance(categories, list):
                raise ValueError(
                    "Сервер вернул некорректный список категорий."
                )

            if not isinstance(rooms, list):
                raise ValueError(
                    "Сервер вернул некорректный список помещений."
                )

            self.succeeded.emit(
                categories_result,
                rooms,
            )

        except ServerResponseError as error:
            self.failed.emit(error.message)

        except NetworkError as error:
            self.failed.emit(str(error))

        except (ValueError, TypeError) as error:
            self.failed.emit(str(error))

        except Exception:
            self.failed.emit(
                "Не удалось загрузить каталог помещений."
            )


class CatalogController(QObject):
    """Управляет загрузкой каталога помещений."""

    catalog_loaded = Signal(dict, list)
    catalog_failed = Signal(str)

    loading_changed = Signal(bool)

    def __init__(
        self,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._worker: CatalogWorker | None = None

        self.categories: list[dict[str, Any]] = []
        self.rooms: list[dict[str, Any]] = []

    @property
    def is_loading(self) -> bool:
        return self._worker is not None

    def load_catalog(self) -> None:
        """Запускает загрузку категорий и помещений."""

        if self._worker is not None:
            return

        self.loading_changed.emit(True)

        worker = CatalogWorker(self)
        self._worker = worker

        worker.succeeded.connect(self._on_success)
        worker.failed.connect(self._on_error)
        worker.finished.connect(self._on_finished)

        worker.start()

    def _on_success(
        self,
        categories_result: dict,
        rooms: list,
    ) -> None:
        """Сохраняет полученные данные каталога."""

        categories = categories_result.get("categories", [])

        self.categories = categories
        self.rooms = rooms

        self.catalog_loaded.emit(
            categories_result,
            rooms,
        )

    def _on_error(self, message: str) -> None:
        """Передаёт ошибку загрузки интерфейсу."""

        self.catalog_failed.emit(message)

    def _on_finished(self) -> None:
        """Освобождает завершившийся поток."""

        self._worker = None
        self.loading_changed.emit(False)