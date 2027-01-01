import io
import ipywidgets as widgets
import ipyvuetify as v
from PIL import Image
from .config import THUMB_SIZE
from .utils import make_square_thumb, image_to_data_uri

def create_fullscreen_dialog():
    dialog = v.Dialog(v_model=False, max_width="95vw")
    image = v.Img(src="", max_width="90vw", max_height="85vh", contain=True)
    caption = v.CardText(children=[])
    close_btn = v.Btn(children=["关闭"], color="primary", class_="mt-2")
    dialog.children = [
        v.Card(children=[
            v.CardText(children=[image]),
            caption,
            v.CardActions(children=[close_btn]),
        ])
    ]
    def on_close(btn, event, data):
        dialog.v_model = False
    close_btn.on_event("click", on_close)
    return dialog, image, caption

def make_thumb_widget(item, open_callback, is_result=False):
    img = item['image']
    name = item['name']
    caption = item.get('text', name) if is_result else name

    canvas = make_square_thumb(img, THUMB_SIZE)
    bio = io.BytesIO()
    canvas.save(bio, format='PNG')
    img_w = widgets.Image(
        value=bio.getvalue(), format='png',
        layout=widgets.Layout(width=f'{THUMB_SIZE}px', height=f'{THUMB_SIZE}px')
    )
    btn = widgets.Button(
        description='全屏',
        layout=widgets.Layout(width=f'{THUMB_SIZE}px', height='24px')
    )
    def on_click(b):
        open_callback(img, f"{name}\n{caption}")
    btn.on_click(on_click)

    return widgets.VBox(
        [img_w, btn],
        layout=widgets.Layout(
            width=f'{THUMB_SIZE}px',
            align_items='center',
            border='1px solid #ddd',
            padding='2px',
        )
    )