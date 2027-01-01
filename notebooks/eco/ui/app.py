import io
import traceback
from pathlib import Path
import ipywidgets as widgets
from IPython.display import display
from PIL import Image, ImageDraw

from .config import THUMB_SIZE, TMP_DIR
from .utils import to_bytes, safe_filename, format_species_display
from .widgets import create_fullscreen_dialog, make_thumb_widget


class SpeciesNetApp:
    def __init__(self, model):
        self.model = model
        self.loaded_images = []
        self.last_results = {}
        self.cached_predictions = None
        self.fp_to_item_map = {}
        self.result_images = []

        # fullscreen dialog
        self.dialog, self.dialog_image, self.dialog_caption = create_fullscreen_dialog()

        # widgets
        self.uploader = widgets.FileUpload(accept='image/*', multiple=True)
        self.status = widgets.HTML(value="<i>尚未加载图片</i>")
        self.thumb_box = widgets.GridBox(
            [],
            layout=widgets.Layout(
                grid_template_columns=f"repeat(auto-fill, {THUMB_SIZE}px)",
                grid_gap="6px",
                width="100%",
            )
        )
        self.result_box = widgets.GridBox(
            [],
            layout=widgets.Layout(
                grid_template_columns=f"repeat(auto-fill, {THUMB_SIZE}px)",
                grid_gap="6px",
                width="100%",
            )
        )
        self.clear_btn = widgets.Button(description="清空全部", button_style='danger')
        self.run_btn = widgets.Button(description="识别全部", button_style='primary')

        self.det_thresh_slider = widgets.FloatSlider(
            value=0.3, min=0.0, max=1.0, step=0.05,
            description='检测阈值:', readout_format='.2f',
            layout=widgets.Layout(width='400px')
        )
        self.species_thresh_slider = widgets.FloatSlider(
            value=0.5, min=0.0, max=1.0, step=0.05,
            description='物种阈值:', readout_format='.2f',
            layout=widgets.Layout(width='400px')
        )

        self.uploader.observe(self._on_upload, names='value')
        self.clear_btn.on_click(self._on_clear)
        self.run_btn.on_click(self._on_run)
        self.det_thresh_slider.observe(self._on_threshold_change, names='value')
        self.species_thresh_slider.observe(self._on_threshold_change, names='value')

    # ---------- fullscreen ----------
    def open_fullscreen(self, img, caption_text=""):
        from .utils import image_to_data_uri
        self.dialog_image.src = image_to_data_uri(img)
        self.dialog_caption.children = [caption_text]
        self.dialog.v_model = True

    # ---------- upload ----------
    def _on_upload(self, change):
        try:
            val = self.uploader.value
            if not val:
                return
            items = list(val) if not isinstance(val, dict) else list(val.values())
            for info in items:
                name = info.get('name', 'unnamed')
                raw = to_bytes(info.get('content', b''))
                if not raw:
                    continue
                if not (raw.startswith(b'\xff\xd8') or raw.startswith(b'\x89PNG') or
                        raw.startswith(b'GIF8') or raw.startswith(b'RIFF') or
                        raw.startswith(b'BM')):
                    continue
                img = Image.open(io.BytesIO(raw))
                img.load()
                self.loaded_images.append({'name': name, 'image': img})
            try:
                self.uploader.value = ()
                self.uploader._counter = 0
            except Exception:
                pass
            self._refresh_thumbs()
        except Exception as e:
            self.status.value = f"<b style='color:red'>上传失败: {e}</b>"
            traceback.print_exc()

    def _refresh_thumbs(self):
        self.thumb_box.children = [
            make_thumb_widget(it, self.open_fullscreen) for it in self.loaded_images
        ]
        self.status.value = f"<b>已加载 {len(self.loaded_images)} 张图片</b>"

    # ---------- run ----------
    def _on_run(self, b):
        if not self.loaded_images:
            self.status.value = "<b style='color:red'>请先上传图片</b>"
            return
        try:
            self.last_results.clear()
            self.fp_to_item_map = {}
            filepaths = []
            for i, item in enumerate(self.loaded_images):
                safe_name = safe_filename(item['name'], i)
                p = TMP_DIR / safe_name
                img_rgb = item['image'].convert('RGB')
                img_rgb.save(p, format='JPEG', quality=95)
                fp = str(p)
                filepaths.append(fp)
                self.fp_to_item_map[fp] = item

            instances_dict = {"instances": [{"filepath": p} for p in filepaths]}
            predictions = self.model.predict(instances_dict=instances_dict)
            self.cached_predictions = predictions

            for pred in predictions.get('predictions', []):
                fp = pred.get('filepath', '')
                item = self.fp_to_item_map.get(fp)
                if item:
                    self.last_results[item['name']] = pred

            self._render_results()
        except Exception as e:
            self.status.value = f"<b style='color:red'>识别失败: {e}</b>"
            traceback.print_exc()

    # ---------- results ----------
    def _render_results(self):
        predictions = self.cached_predictions
        if predictions is None:
            return
        det_thresh = self.det_thresh_slider.value
        species_thresh = self.species_thresh_slider.value
        self.result_images = []

        for pred in predictions.get('predictions', []):
            fp = pred.get('filepath', '')
            img_item = self.fp_to_item_map.get(fp)
            if img_item is None:
                continue
            orig_name = img_item['name']
            detections = pred.get('detections', [])
            kept = [d for d in detections if d.get('conf', 0) >= det_thresh]

            img_vis = img_item['image'].copy()
            draw = ImageDraw.Draw(img_vis)
            W, H = img_vis.size
            caption_lines = []

            for i, det in enumerate(kept):
                label = det.get('label', '')
                conf = det.get('conf', 0)
                bbox = det.get('bbox')
                caption_lines.append(f"框{i+1}: {label} conf={conf:.3f}")
                if bbox:
                    x, y, w, h = bbox
                    x1, y1 = int(x * W), int(y * H)
                    x2, y2 = int((x + w) * W), int((y + h) * H)
                    draw.rectangle([x1, y1, x2, y2], outline='red', width=3)

                disp_label = label
                proc_cls = det.get('processed_classification')
                if proc_cls and isinstance(proc_cls, dict) and proc_cls.get('score', 0) >= species_thresh:
                    disp_label = format_species_display(proc_cls.get('class', ''))
                else:
                    raw_cls = det.get('raw_classifications')
                    if raw_cls and isinstance(raw_cls, dict):
                        classes = raw_cls.get('classes', [])
                        scores = raw_cls.get('scores', [])
                        if classes and scores and scores[0] >= species_thresh:
                            disp_label = format_species_display(classes[0])

                if bbox:
                    draw.text((x1, max(y1 - 15, 0)), disp_label, fill='red')
                caption_lines.append(f"  识别: {disp_label}")

            text = "\n".join(caption_lines)
            self.result_images.append({'name': orig_name, 'image': img_vis, 'text': text})

        self.result_box.children = [
            make_thumb_widget(it, self.open_fullscreen, is_result=True)
            for it in self.result_images
        ]
        self.status.value = f"<b>识别完成，共 {len(self.result_images)} 张</b>"

    def _on_threshold_change(self, change):
        if self.cached_predictions is not None:
            self._render_results()

    # ---------- clear ----------
    def _on_clear(self, b):
        self.loaded_images.clear()
        self.last_results.clear()
        self.cached_predictions = None
        self.fp_to_item_map = {}
        self.result_images = []
        try:
            self.uploader.value = ()
            self.uploader._counter = 0
        except Exception:
            pass
        self.thumb_box.children = []
        self.result_box.children = []
        self.status.value = "<i>已清空</i>"
        for f in TMP_DIR.glob("*"):
            try:
                f.unlink()
            except Exception:
                pass

    # ---------- display ----------
    def display(self):
        return widgets.VBox([
            self.uploader,
            self.status,
            self.thumb_box,
            widgets.HBox([self.run_btn, self.clear_btn]),
            self.det_thresh_slider,
            self.species_thresh_slider,
            self.result_box,
            self.dialog,
        ])


def create_app(model):
    app = SpeciesNetApp(model)
    display(app.display())
    return app