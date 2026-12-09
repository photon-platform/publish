"""Image processing logic."""

import hashlib
import logging
import os
import re
import shutil
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

_LOGGER = logging.getLogger(__name__)
_RASTER_EXTS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"})
CARD_SPECS: dict[str, dict[str, int]] = {
    "thumb": {"max_w": 480, "max_h": 960, "quality": 82},
    "hero": {"max_w": 960, "max_h": 1920, "quality": 85},
}


class ImageProcessor:
    """Handles image processing including resizing, format conversion (WebP), and caching."""

    def __init__(self, app: Any) -> None:
        """Initialize the ImageProcessor.

        Args:
            app: The Sphinx application instance.

        """
        self.app = app
        self.srcdir = Path(app.srcdir)
        self.outdir = Path(app.outdir)

        # Internal cache directory (persistent across builds if config allows)
        doctreedir = getattr(app, "doctreedir", None)
        if doctreedir:
            self.cache_dir = Path(doctreedir).parent / "photon_cache"
        else:
            self.cache_dir = self.outdir.parent / "photon_cache"
        self.final_images_dir = self.outdir / "_images"
        self.thumbs_dir = self.outdir / "_thumbs"

        self.ensure_dirs()

    def ensure_dirs(self) -> None:
        """Ensure that the cache and final image directories exist."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.final_images_dir.mkdir(parents=True, exist_ok=True)

    def get_image_hash(self, source_path: Path, width: int, options: str) -> str:
        """Generate a unique hash based on file content and processing options.

        Args:
            source_path: Path to the source image.
            width: Width of the resized image.
            options: String representation of processing options.

        Returns:
            The SHA256 hash of the image and options.

        """
        hasher = hashlib.sha256()
        
        # Hash file content
        with open(source_path, 'rb') as f:
            chunk = f.read(8192)
            while chunk:
                hasher.update(chunk)
                chunk = f.read(8192)

                
        # Hash parameters
        params = f"{width}-{options}".encode()
        hasher.update(params)
        
        return hasher.hexdigest()

    def process_image(self, rel_source_path: str, options: dict | None = None) -> dict[str, str]:
        """Process an image generating variants.
        
        Returns:
            dict: Paths to the processed 'main' and 'thumb' images relative to output root.

        """
        options = options or {}
        
        logical_srcdir = Path(os.path.normpath(self.srcdir))
        logical_path = Path(os.path.normpath(self.srcdir / rel_source_path))
        abs_source_path = logical_path.resolve()

        if not abs_source_path.exists():
            raise FileNotFoundError(f"Image not found: {abs_source_path}")

        # Specs
        specs = {
            'main': {'width': 800, 'lossless': True, 'quality': None},
            'thumb': {'width': 300, 'lossless': False, 'quality': 80}
        }

        results = {}
        original_stem = abs_source_path.stem

        # Calculate relative path of the source directory from srcdir
        try:
            rel_dir = logical_path.parent.relative_to(logical_srcdir)
        except ValueError:
            try:
                rel_dir = logical_path.parent.relative_to(logical_srcdir.parent)
            except ValueError:
                try:
                    rel_dir = abs_source_path.parent.relative_to(self.srcdir)
                except ValueError:
                    rel_dir = abs_source_path.parent.relative_to(self.srcdir.parent)

        if abs_source_path.suffix.lower() == '.svg':
            dest_dir = self.outdir / rel_dir
            dest_dir.mkdir(parents=True, exist_ok=True)
            original_dest_path = dest_dir / abs_source_path.name
            if not original_dest_path.exists() or original_dest_path.stat().st_mtime < abs_source_path.stat().st_mtime:
                shutil.copy2(abs_source_path, original_dest_path)

            images_dest_path = self.final_images_dir / abs_source_path.name
            if not images_dest_path.exists() or images_dest_path.stat().st_mtime < abs_source_path.stat().st_mtime:
                shutil.copy2(abs_source_path, images_dest_path)

            svg_rel = (rel_dir / abs_source_path.name).as_posix()
            return {
                'main': svg_rel,
                'thumb': svg_rel,
                'original': svg_rel,
                'is_svg': True,
            }

        is_epub = getattr(getattr(self.app, "builder", None), "name", "") == "epub"
        if is_epub:
            dest_dir = self.outdir / rel_dir
            dest_dir.mkdir(parents=True, exist_ok=True)
            original_dest_path = dest_dir / abs_source_path.name
            if not original_dest_path.exists() or original_dest_path.stat().st_mtime < abs_source_path.stat().st_mtime:
                shutil.copy2(abs_source_path, original_dest_path)
            orig_rel = (rel_dir / abs_source_path.name).as_posix()
            return {
                'main': orig_rel,
                'thumb': orig_rel,
                'original': orig_rel,
            }
        
        for variant, spec in specs.items():
            img_hash = self.get_image_hash(abs_source_path, spec['width'], str(spec))
            short_hash = img_hash[:8]
            filename = f"{original_stem}_{spec['width']}w_{short_hash}.webp"
            
            # Cache location remains flat or structured? Flat is easier for cache management, 
            # but structured output is requested. Let's keep cache flat for simplicity/uniqueness 
            # (since hash is unique) OR structure it too. Flat cache is fine.
            cached_path = self.cache_dir / filename
            
            # Final path mirrors source structure
            dest_dir = self.outdir / rel_dir
            dest_dir.mkdir(parents=True, exist_ok=True)
            final_path = dest_dir / filename
            
            # Check cache
            if not cached_path.exists():
                self._generate_variant(abs_source_path, cached_path, spec)
            
            # Copy to build output
            if not final_path.exists() or final_path.stat().st_mtime < cached_path.stat().st_mtime:
                shutil.copy2(cached_path, final_path)
            
            # Return path relative to output root (e.g. usage/figures/img.webp)
            # This is what 'pathto' expects for resource=1
            results[variant] = (rel_dir / filename).as_posix()
            
        # Also copy the original file to the destination
        original_dest_path = self.outdir / rel_dir / abs_source_path.name
        if not original_dest_path.exists() or original_dest_path.stat().st_mtime < abs_source_path.stat().st_mtime:
            shutil.copy2(abs_source_path, original_dest_path)
        
        results['original'] = (rel_dir / abs_source_path.name).as_posix()
            
        return results

    def _generate_variant(self, source_path: Path, output_path: Path, spec: dict[str, Any]) -> None:
        """Process the image using Pillow."""
        with Image.open(source_path) as img:
            # Handle RGBA for WebP. If preserving transparency, RGBA is fine.
            # Convert palette mode to RGBA/RGB
            if img.mode == 'P':
                img = img.convert('RGBA')

            width = spec['width']
            
            # Create a copy to resize
            # Use Image.thumbnail to preserve aspect ratio (never crops)
            # For thumbnails, specs said "max-width: 300px", so thumbnail is appropriate.
            # If we wanted exact squares, we'd use ImageOps.fit
            
            processed = img.copy()
            processed.thumbnail((width, width), Image.Resampling.LANCZOS)
            
            save_kwargs = {'format': 'WEBP'}
            if spec['lossless']:
                save_kwargs['lossless'] = True
            else:
                save_kwargs['quality'] = spec['quality']
                
            processed.save(output_path, **save_kwargs)

    def process_card_image(self, source_path: Path | str) -> dict[str, Any] | None:
        """Generate cached WebP `thumb` (480w) and `hero` (960w) card variants in `outdir/_thumbs`.

        Returns a dict containing relative URIs and intrinsic pixel dimensions, or `None`
        if `source_path` is not a readable raster image.
        """
        if getattr(getattr(self.app, "builder", None), "name", "") == "epub":
            return None

        src = Path(source_path).resolve()
        if not src.is_file() or src.suffix.lower() not in _RASTER_EXTS:
            return None

        try:
            mtime_ns = src.stat().st_mtime_ns
        except OSError:
            return None

        build_cache: dict[tuple[str, int], dict[str, Any]] | None = getattr(
            self.app, "_photon_card_thumb_cache", None
        )
        if build_cache is None and hasattr(self.app, "__dict__"):
            build_cache = {}
            self.app._photon_card_thumb_cache = build_cache

        cache_key = (str(src), mtime_ns)
        if build_cache is not None and cache_key in build_cache:
            cached_res = build_cache[cache_key]
            thumb_rel = cached_res.get("thumb", "")
            if thumb_rel and (self.outdir / thumb_rel).is_file():
                return dict(cached_res)

        stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", src.stem).strip("_")[:48] or "img"
        self.thumbs_dir.mkdir(parents=True, exist_ok=True)
        out: dict[str, Any] = {}

        try:
            for preset, spec in CARD_SPECS.items():
                img_hash = self.get_image_hash(
                    src,
                    spec["max_w"],
                    f"card-{preset}-{spec['max_h']}-q{spec['quality']}-v1",
                )
                short_hash = img_hash[:10]
                filename = f"{stem}_{preset}_{short_hash}.webp"
                cached_path = self.cache_dir / filename
                final_path = self.thumbs_dir / filename

                if not cached_path.is_file():
                    with Image.open(src) as raw_img:
                        img = ImageOps.exif_transpose(raw_img)
                        if img.mode in ("RGBA", "LA") or (
                            img.mode == "P" and "transparency" in img.info
                        ):
                            img = img.convert("RGBA")
                        elif img.mode != "RGB":
                            img = img.convert("RGB")
                        else:
                            img = img.copy()

                        img.thumbnail(
                            (spec["max_w"], spec["max_h"]),
                            Image.Resampling.LANCZOS,
                        )
                        img.save(
                            cached_path,
                            format="WEBP",
                            quality=spec["quality"],
                            method=5,
                        )

                if (
                    not final_path.is_file()
                    or final_path.stat().st_mtime < cached_path.stat().st_mtime
                ):
                    shutil.copy2(cached_path, final_path)

                with Image.open(final_path) as out_img:
                    w, h = out_img.size

                out[preset] = f"_thumbs/{filename}"
                out[f"{preset}_width"] = int(w)
                out[f"{preset}_height"] = int(h)
        except (OSError, ValueError, RuntimeError) as exc:
            _LOGGER.warning("Skipping card thumbnail for %s: %s", src, exc)
            return None

        if build_cache is not None:
            build_cache[cache_key] = dict(out)
        return out
