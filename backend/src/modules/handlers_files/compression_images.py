import asyncio
import logging
import shutil
import uuid
from pathlib import Path
from typing import Tuple

from fastapi import UploadFile
from PIL import Image, ImageSequence, UnidentifiedImageError

# Защита от декомпрессионных бомб (максимум 50 млн пикселей на кадр и суммарно для анимации)
Image.MAX_IMAGE_PIXELS = 50_000_000
MAX_ANIMATION_FRAMES = 60
MAX_TOTAL_ANIMATION_PIXELS = 50_000_000

from src.core.config import Config
from src.modules.handlers_files.exception import (
    InvalidImageFormat,
    FileTooLarge,
    ImageCompressionError,
)

logger = logging.getLogger(__name__)


def _compress_image_sync(
    source_image_path: Path,
    output_temp: Path,
    target_path: Path,
    max_size: Tuple[int, int],
    quality: int,
    keep_aspect_ratio: bool,
    lossless: bool,
) -> None:
    """
    Синхронная CPU-bound компрессия и ресайз WebP-изображения.
    Выполняется в отдельном потоке пула worker-ов (asyncio.to_thread).
    """
    try:
        with Image.open(source_image_path) as img:
            if img.format != "WEBP":
                raise InvalidImageFormat(f"Файл имеет формат {img.format}, ожидается WEBP.")

            n_frames = getattr(img, "n_frames", 1)
            is_animated = getattr(img, "is_animated", False) and n_frames > 1
            width, height = img.size
            if width <= 0 or height <= 0 or (width * height) > Image.MAX_IMAGE_PIXELS:
                raise InvalidImageFormat("Изображение превышает допустимое разрешение.")

            if is_animated:
                if n_frames > MAX_ANIMATION_FRAMES:
                    raise InvalidImageFormat(
                        f"Анимация содержит слишком много кадров (максимум {MAX_ANIMATION_FRAMES})."
                    )
                if (width * height * n_frames) > MAX_TOTAL_ANIMATION_PIXELS:
                    raise InvalidImageFormat(
                        "Анимация превышает допустимый суммарный объём пикселей."
                    )
                frames = []
                durations = []
                for idx, frame in enumerate(ImageSequence.Iterator(img)):
                    if idx >= MAX_ANIMATION_FRAMES:
                        break
                    fw, fh = frame.size
                    if (fw * fh) > Image.MAX_IMAGE_PIXELS:
                        raise InvalidImageFormat("Кадр анимации превышает допустимое разрешение.")
                    f = frame.copy()
                    if keep_aspect_ratio:
                        f.thumbnail(max_size, Image.Resampling.LANCZOS)
                    else:
                        f = f.resize(max_size, Image.Resampling.LANCZOS)
                    frames.append(f)
                    durations.append(frame.info.get("duration", img.info.get("duration", 100)))

                duration = durations if any(d != durations[0] for d in durations) else durations[0]

                frames[0].save(
                    output_temp,
                    format="WEBP",
                    save_all=True,
                    append_images=frames[1:],
                    quality=quality,
                    lossless=lossless,
                    loop=img.info.get("loop", 0),
                    duration=duration,
                )
            else:
                img_copy = img.copy()
                if keep_aspect_ratio:
                    img_copy.thumbnail(max_size, Image.Resampling.LANCZOS)
                else:
                    img_copy = img_copy.resize(max_size, Image.Resampling.LANCZOS)

                img_copy.save(
                    output_temp,
                    format="WEBP",
                    quality=quality,
                    lossless=lossless,
                )

        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(output_temp, target_path)

    except InvalidImageFormat:
        raise
    except Image.DecompressionBombError:
        raise InvalidImageFormat("Изображение превышает допустимый размер (decompression bomb).") from None
    except (UnidentifiedImageError, OSError) as e:
        logger.warning("Invalid or corrupted WebP image: %s", type(e).__name__)
        raise InvalidImageFormat("Не удалось открыть WebP-изображение или файл поврежден.") from None
    except Exception as e:
        logger.error("Image compression failed: %s", type(e).__name__)
        raise ImageCompressionError("Ошибка при сжатии WebP-изображения.") from None


class CompressionImages:
    CHUNK_SIZE: int = 64 * 1024  # 64 KB

    def __init__(
        self,
        config: Config | None = None,
    ):
        self.config = config
        max_mb = getattr(
            getattr(config, "allowed_extensions", None), "max_image_size_mb", 15
        )
        self.max_file_size_bytes = max_mb * 1024 * 1024

    def _validate_webp_file(self, filename: str | None) -> None:
        """
        Проверяет, что расширение файла действительно .webp.
        :raises InvalidImageFormat: если расширение не .webp или отсутствует.
        """
        if not filename:
            raise InvalidImageFormat("Имя файла не передано.")

        suffix = Path(filename).suffix.lower()
        if suffix != ".webp":
            raise InvalidImageFormat(
                f"Недопустимый формат файла '{suffix}'. Для сжатия поддерживается только формат .webp."
            )

    async def compress_webp(
        self,
        file: Path | UploadFile,
        dest: Path | None = None,
        max_size: Tuple[int, int] = (512, 512),
        quality: int = 80,
        keep_aspect_ratio: bool = True,
        lossless: bool = False,
    ) -> Path:
        """
        Сжимает переданное WebP-изображение до max_size (по умолчанию Full HD 1920x1920).
        Выполняет обработку в отдельном потоке worker-ов (asyncio.to_thread).

        :param file: Путь к файлу Path или объект UploadFile с расширением .webp.
        :param dest: Путь для сохранения результата. Если None, перезаписывает исходный файл Path.
        :param max_size: Максимальное разрешение (ширина, высота), по умолчанию (1920, 1920).
        :param quality: Качество сжатия WebP (1-100), по умолчанию 80.
        :param keep_aspect_ratio: Сохранять ли пропорции (по умолчанию True).
        :param lossless: Использовать ли сжатие без потерь.
        :return: Path к сохраненному сжатому файлу .webp.
        :raises InvalidImageFormat: Если формат файла не .webp или файл поврежден.
        :raises FileTooLarge: Если размер файла превышает лимит.
        :raises ImageCompressionError: При ошибке во время сжатия/сохранения.
        """
        # Валидация входных данных и имени файла
        if isinstance(file, UploadFile):
            self._validate_webp_file(file.filename)
            filename = file.filename or f"image_{uuid.uuid4().hex}.webp"
        elif isinstance(file, (str, Path)):
            file_path = Path(file)
            if not file_path.exists():
                raise InvalidImageFormat(f"Файл '{file_path}' не существует.")
            self._validate_webp_file(file_path.name)
            filename = file_path.name
        else:
            raise InvalidImageFormat(f"Неподдерживаемый тип входных данных: {type(file)}")

        # Определение целевого пути
        if dest is not None:
            dest_path = Path(dest)
            if dest_path.is_dir() or not dest_path.suffix:
                target_path = (dest_path / filename).with_suffix(".webp").resolve()
            else:
                target_path = dest_path.with_suffix(".webp").resolve()
        else:
            if isinstance(file, (str, Path)):
                target_path = Path(file).resolve()
            else:
                if self.config and hasattr(self.config, "paths") and hasattr(self.config.paths, "temp"):
                    target_path = (self.config.paths.temp / f"compressed_{uuid.uuid4().hex}_{filename}").resolve()
                else:
                    target_path = Path(f"compressed_{uuid.uuid4().hex}_{filename}").resolve()

        target_path.parent.mkdir(parents=True, exist_ok=True)

        temp_dir = (
            self.config.paths.temp
            if (self.config and hasattr(self.config, "paths") and hasattr(self.config.paths, "temp"))
            else target_path.parent
        )
        temp_file_path = (temp_dir / f"temp_compress_{uuid.uuid4().hex}.webp").resolve()
        output_temp = (temp_dir / f"out_compress_{uuid.uuid4().hex}.webp").resolve()

        try:
            # Получаем путь к исходному файлу
            if isinstance(file, UploadFile):
                total_size = 0
                with open(temp_file_path, "wb") as temp_file:
                    while chunk := await file.read(self.CHUNK_SIZE):
                        total_size += len(chunk)
                        if total_size > self.max_file_size_bytes:
                            limit_mb = self.max_file_size_bytes // (1024 * 1024)
                            raise FileTooLarge(
                                f"Размер файла превышает максимально допустимый ({limit_mb} МБ)."
                            )
                        temp_file.write(chunk)
                if total_size == 0:
                    raise InvalidImageFormat("Файл пуст.")
                source_image_path = temp_file_path
            else:
                source_image_path = Path(file)

            await asyncio.to_thread(
                _compress_image_sync,
                source_image_path,
                output_temp,
                target_path,
                max_size,
                quality,
                keep_aspect_ratio,
                lossless,
            )

        finally:
            if temp_file_path.exists():
                temp_file_path.unlink(missing_ok=True)
            if output_temp.exists():
                output_temp.unlink(missing_ok=True)
            if isinstance(file, UploadFile):
                await file.seek(0)

        return target_path
