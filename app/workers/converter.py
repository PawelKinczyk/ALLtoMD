"""Converter worker — QThread wrapper around app.core.pipeline.ConversionPipeline."""

import logging

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.pipeline import ConversionPipeline

logger = logging.getLogger(__name__)


class ConverterThread(QThread):
    """QThread wrapper — emits conversion_* signals instead of overriding QThread.finished."""

    conversion_progress = pyqtSignal(int, int, str)       # current, total, message
    conversion_log = pyqtSignal(str, str)                 # message, level (info/warn/error)
    conversion_attachment = pyqtSignal(int, str)            # count, source_name
    conversion_finished = pyqtSignal(dict)
    conversion_cancelled = pyqtSignal()

    def __init__(
        self,
        items,
        source_dir,
        output_dir,
        ocr_lang,
        copy_originals,
        update_mode,
        tesseract_cmd,
        extract_images=True,
        embed_images_inline=True,
        process_pool_xml=False,
        ocr_max_side=4000,
        ocr_psm=0,
        user_tags=None,
        custom_attrs=None,
        ai_endpoint="",
        ai_key="",
        ai_model="",
        ai_auto_tags=False,
        ai_auto_summary=False,
        ai_tag_mode="free",
        ai_max_chars=32_000,
        generate_moc=False,
        folder_tags_enabled=False,
        folder_tags_depth=1,
        title_dot_replacement="",
        template_dir=None,
    ):
        super().__init__()
        self._items = items
        self._source_dir = source_dir
        self._output_dir = output_dir
        self._ocr_lang = ocr_lang
        self._copy_originals = copy_originals
        self._update_mode = update_mode
        self._tesseract_cmd = tesseract_cmd
        self._extract_images = extract_images
        self._embed_images_inline = embed_images_inline
        self._process_pool_xml = process_pool_xml
        self._ocr_max_side = ocr_max_side
        self._ocr_psm = ocr_psm
        self._user_tags = user_tags or []
        self._custom_attrs = custom_attrs or {}
        self._ai_endpoint = ai_endpoint
        self._ai_key = ai_key
        self._ai_model = ai_model
        self._ai_auto_tags = ai_auto_tags
        self._ai_auto_summary = ai_auto_summary
        self._ai_tag_mode = ai_tag_mode
        self._ai_max_chars = ai_max_chars
        self._generate_moc = generate_moc
        self._folder_tags_enabled = folder_tags_enabled
        self._folder_tags_depth = folder_tags_depth
        self._title_dot_replacement = title_dot_replacement
        self._template_dir = template_dir

    def run(self):
        pipeline = ConversionPipeline(
            items=self._items,
            source_dir=self._source_dir,
            output_dir=self._output_dir,
            ocr_lang=self._ocr_lang,
            copy_originals=self._copy_originals,
            update_mode=self._update_mode,
            tesseract_cmd=self._tesseract_cmd,
            extract_images=self._extract_images,
            embed_images_inline=self._embed_images_inline,
            process_pool_xml=self._process_pool_xml,
            ocr_max_side=self._ocr_max_side,
            ocr_psm=self._ocr_psm,
            user_tags=self._user_tags,
            custom_attrs=self._custom_attrs,
            ai_endpoint=self._ai_endpoint,
            ai_key=self._ai_key,
            ai_model=self._ai_model,
            ai_auto_tags=self._ai_auto_tags,
            ai_auto_summary=self._ai_auto_summary,
            ai_tag_mode=self._ai_tag_mode,
            ai_max_chars=self._ai_max_chars,
            generate_moc=self._generate_moc,
            folder_tags_enabled=self._folder_tags_enabled,
            folder_tags_depth=self._folder_tags_depth,
            title_dot_replacement=self._title_dot_replacement,
            template_dir=self._template_dir,
            on_progress=lambda cur, tot, msg: self.conversion_progress.emit(cur, tot, msg),
            on_log=lambda msg, lvl: self.conversion_log.emit(msg, lvl),
            on_attachment=lambda cnt, src: self.conversion_attachment.emit(cnt, src),
            is_cancelled=self.isInterruptionRequested,
        )

        result = pipeline.execute()

        if self.isInterruptionRequested():
            self.conversion_cancelled.emit()
        else:
            self.conversion_finished.emit(result)
