-- Миграция 001: номер помещения должен быть уникален только среди
-- АКТИВНЫХ помещений.
--
-- Зачем: после деактивации помещения его номер оставался занятым, и
-- создать новое помещение с тем же номером было нельзя. Деактивированная
-- запись нужна для истории бронирований, поэтому удалять её нельзя.
--
-- Запуск (один раз для уже созданной базы):
--   psql -U postgres -d room_booking_db -f server/database/migrations/001_room_number_unique_for_active.sql
--
-- Скрипт можно запускать повторно.

BEGIN;

ALTER TABLE rooms
    DROP CONSTRAINT IF EXISTS rooms_room_number_key;

CREATE UNIQUE INDEX IF NOT EXISTS uq_rooms_active_room_number
    ON rooms (room_number)
    WHERE is_active;

COMMIT;
