"""球员、衣物共用图片选择、中文输入、删除确认和窗口生命周期。"""
import sys
import pygame
from Functions import Character as ch
from Functions import Wardrobe, Language
from Functions.Language import tr


class PhotoTooLarge(ValueError):
    pass


def read_photo(path, size=ch.PORTRAIT_SIZE):
    from PIL import Image, ImageOps
    with Image.open(path) as source:
        if source.width * source.height > 50000000:
            raise PhotoTooLarge(tr("Choose an image under 50 megapixels."))
        source.draft("RGB", (320, 360))
        image = ImageOps.exif_transpose(source).convert("RGBA")
        return ImageOps.pad(image, size, method=Image.Resampling.LANCZOS)


def edit_player(player=None):
    if sys.platform == "darwin":
        from Functions.MacDialogs import edit
        return edit(player, False)
    return _editor(player, outfit=False)


def edit_outfit(item=None):
    if sys.platform == "darwin":
        from Functions.MacDialogs import edit
        return edit(item, True)
    return _editor(item, outfit=True)


def _confirm_delete(root, item, outfit, title):
    from tkinter import messagebox
    prompt = ("Remove “{}” from the wardrobe? The original image will be kept." if outfit else
              "Remove “{}” from the roster?\nSaved data will be moved to the local Deleted folder.")
    if not messagebox.askyesno(tr(title), tr(prompt, item.display_name),
                              icon=messagebox.WARNING, default=messagebox.NO, parent=root):
        return False
    if outfit:
        return True
    # 明确第二次确认。关闭窗口、按 Esc 或直接回车均不会删除球员。
    return messagebox.askokcancel(
        tr(title), tr("Delete “{}” now? You can undo changes until you leave Customs.", item.display_name),
        icon=messagebox.WARNING, default=messagebox.CANCEL, parent=root)


def _editor(item, outfit, *, actions=ch):
    import tkinter as tk
    from tkinter import filedialog, colorchooser, messagebox
    from PIL import Image, ImageTk

    editing = item is not None
    star = editing and not outfit and item.key in ch.STAR_KEYS
    root = tk.Tk()
    root.withdraw()
    root.title(tr("Outfit Editor" if outfit else "Player Editor"))
    root.resizable(False, False)
    windows = root.tk.call("tk", "windowingsystem") == "win32"
    if windows:
        from Functions.WindowsIme import position_candidates
    elif root.tk.call("tk", "windowingsystem") == "x11":
        root.tk.call("tk", "useinputmethods", True)
    navy, white, mint = "#101f36", "#f7f9fc", "#5cefbb"
    if star:
        navy, mint = "#071e67", "#97eaff"
        root.title(item.display_name + (" · 场上形象" if Language.current == "zh" else " · Match avatar"))
    root.configure(bg=navy, padx=24, pady=18)
    aqua = root.tk.call("tk", "windowingsystem") == "aqua"
    font = ("PingFang SC", 13) if aqua else ("Microsoft YaHei UI", 11)
    make_button = tk.Button
    if aqua:
        from Functions.MacDialogs import editor_button
        make_button = editor_button(tk)
    if outfit:
        photos = [item.image if editing else None]
        title = "Edit Outfit" if editing else "Add Outfit"
        save_label, delete_label = "Save Outfit", "Delete Outfit"
        save_error, delete_error = "Cannot Save Outfit", "Cannot Delete Outfit"
    else:
        photos = list(item.sides[0]) if editing else [None] * 3
        title = "Edit Player" if editing else "Add Player"
        save_label, delete_label = "Save Player", "Delete Player"
        save_error, delete_error = "Cannot Save Player", "Cannot Delete Player"
    buttons = []
    flip_buttons = []
    # 翻转两次时恢复原对象，保存时可保留内置球员原有的 2P 照片。
    originals = photos.copy()
    changed = False
    timer = None

    def close():
        if timer is not None:
            root.after_cancel(timer)
        root.destroy()

    def show_photo(i):
        photo = photos[i]
        high_res = outfit and editing and photo is item.image and item.preview is not None
        if high_res:
            photo = item.preview
        image = Image.frombytes("RGBA", photo.get_size(), pygame.image.tostring(photo, "RGBA"))
        if outfit and not high_res:
            image = image.resize((image.width * 2, image.height * 2), Image.Resampling.LANCZOS)
        elif not outfit:
            # 只缩小按钮上的预览，保留完整的原图数据供保存和翻转。
            image.thumbnail((136, 153), Image.Resampling.LANCZOS)
        preview = ImageTk.PhotoImage(image, master=root)
        buttons[i].configure(image=preview, text="")
        buttons[i].image = preview
        if not outfit:
            flipped = photo is not originals[i]
            flip_buttons[i].configure(state=tk.NORMAL, cursor="hand2",
                                      bg=mint if flipped else "#244361",
                                      fg=navy if flipped else white)

    def flip_photo(i):
        source = originals[i]
        if source is None:
            return
        photos[i] = pygame.transform.flip(source, True, False) if photos[i] is source else source
        show_photo(i)

    def choose_photo(i):
        path = filedialog.askopenfilename(parent=root, title=tr("Choose Photo"),
            filetypes=[(tr("Photos"), "*.jpg *.jpeg *.png *.webp *.bmp"), (tr("All files"), "*.*")])
        if not path:
            return
        try:
            image = read_photo(path, Wardrobe.SIZE if outfit else ch.PORTRAIT_SIZE)
            photos[i] = originals[i] = pygame.image.fromstring(image.tobytes(), image.size, "RGBA")
            show_photo(i)
            if outfit:
                detect_outfit()
        except PhotoTooLarge as error:
            messagebox.showerror(tr("Cannot Open Photo"), str(error), parent=root)
        except Exception:
            messagebox.showerror(tr("Cannot Open Photo"), tr("Choose a valid JPG, PNG, WebP or BMP image."), parent=root)

    def reset_photos():
        # 先更新预览，只有按下保存才会写入个人目录。
        for i, image in enumerate(ch.ChampionsPhotos.sprites(ch.STAR_KEYS.index(item.key))):
            photos[i] = originals[i] = image
            show_photo(i)

    def set_swatch(button, rgb):
        value = "#%02X%02X%02X" % rgb
        r, g, b = rgb
        ink = "#101623" if .299*r + .587*g + .114*b > 145 else "#ffffff"
        button.configure(bg=value, activebackground=value, text=value, fg=ink, activeforeground=ink)

    def detect_outfit():
        if photos[0] is None:
            return
        source = item.preview if editing and photos[0] is item.image and item.preview else photos[0]
        for button, rgb in zip(swatches, Wardrobe.detect_colors(source)):
            set_swatch(button, rgb)
        detect_button.configure(state=tk.NORMAL)

    def choose_color(button):
        title = "Choose team color" if outfit else "Choose Player Color"
        value = colorchooser.askcolor(parent=root, initialcolor=button["bg"], title=tr(title))[1]
        if value:
            if outfit:
                set_swatch(button, rgb_from_tk(value))
            else:
                button.configure(bg=value, activebackground=value)

    def rgb_from_tk(value):
        return tuple(c // 257 for c in root.winfo_rgb(value))

    def save():
        nonlocal changed
        try:
            if outfit:
                colors = tuple(rgb_from_tk(button["bg"]) for button in swatches)
                actions.save_outfit(item, names["en"].get(), photos[0], zh_name=names["zh"].get(),
                               nick=short_name.get(), colors=colors)
            elif star:
                actions.update_player(item, item.name, item.nick, item.col, photos, zh_name=item.zh_name)
            else:
                rgb = rgb_from_tk(swatch["bg"])
                args = (names["en"].get(), short_name.get(), rgb, photos)
                if editing:
                    actions.update_player(item, *args, zh_name=names["zh"].get())
                else:
                    actions.add_player(*args, zh_name=names["zh"].get())
        except ValueError as error:
            messagebox.showerror(tr(save_error), str(error), parent=root)
            return
        except (OSError, pygame.error):
            messagebox.showerror(tr(save_error),
                                 tr("Check the game folder's write permissions and available space."), parent=root)
            return
        changed = True
        close()

    def delete():
        nonlocal changed
        if len(ch.shirts if outfit else ch.personal_players()) <= 1:
            hint = "Keep at least one outfit in the wardrobe." if outfit else "Keep at least one player on the roster."
            messagebox.showerror(tr(delete_error), tr(hint), parent=root)
            return
        if not _confirm_delete(root, item, outfit, delete_label):
            return
        try:
            if outfit:
                actions.delete_outfit(item)
            else:
                actions.delete_player(item)
        except (OSError, ValueError):
            messagebox.showerror(tr(delete_error),
                                 tr("Check the game folder's write permissions and available space."), parent=root)
            return
        changed = True
        close()

    def label(text, row, column, span=1, size=11, color=white, *values):
        tk.Label(root, text=tr(text, *values), font=(font[0], size, "bold"), bg=navy, fg=color).grid(
            row=row, column=column, columnspan=span, pady=5)

    def update_caret(event):
        entry = event.widget
        index = entry.index(tk.INSERT)
        count = entry.index(tk.END)
        if count:
            x, y, width, height = entry.bbox(min(index, count-1))
            if index == count:
                x += width
        else:
            x, y, height = entry.winfo_width() // 2, 2, entry.winfo_height() - 4
        root.tk.call("tk", "caret", entry, "-x", x, "-y", y, "-height", max(1, height))
        if windows:
            position_candidates(entry, x, y, max(1, height))

    def text_entry(row, column, value="", span=1):
        field = tk.Entry(root, font=font, width=13, justify="center")
        field.insert(0, value)
        field.grid(row=row, column=column, columnspan=span, padx=7, pady=4, ipady=5, sticky="ew")
        if aqua:
            return field  # Aqua places its own IME candidates.
        for event in ("<FocusIn>", "<ButtonRelease-1>", "<KeyRelease>"):
            field.bind(event, update_caret, add=True)
        return field

    if star:
        tk.Label(root, text=root.title(), font=(font[0], 17, "bold"), bg=navy, fg=white).grid(
            row=0, column=0, columnspan=3, pady=6)
    else:
        label(title, 0, 0, 3, 18, mint)
    for i in range(3):
        root.columnconfigure(i, weight=1, uniform="photo", minsize=145 if outfit else 175)
    if not outfit:
        label("Preview shows 1P by default. Use right-facing photos. 2P is mirrored.",
              1, 0, 3, 10, "#b5cbe1")
    blank = tk.PhotoImage(master=root, width=1, height=1)
    for i in range(len(photos)):
        if not outfit:
            label(("Normal", "Goal Celebration", "Goal Conceded")[i], 2, i)
        button = make_button(root, text=tr("+ Choose Photo"), image=blank, cursor="hand2",
                           compound="center", bg="#304662", fg=white, relief="flat", font=font,
                           width=166, height=154, command=lambda i=i: choose_photo(i))
        button.grid(row=2 if outfit else 3, column=i, columnspan=3 if outfit else 1, padx=7, pady=4, sticky="ew")
        buttons.append(button)
    if not outfit:
        for i in range(3):
            flip = make_button(root, text=tr("Flip horizontally"), command=lambda i=i: flip_photo(i),
                             font=(font[0], 10, "bold"), relief="flat", state=tk.DISABLED,
                             bg="#20334b", disabledforeground="#91a6ba",
                             activebackground="#a1f9dc", activeforeground=navy)
            flip.grid(row=4, column=i, padx=7, pady=(0, 3), sticky="ew")
            flip_buttons.append(flip)
    for i, photo in enumerate(photos):
        if photo is not None:
            show_photo(i)

    names = {}
    order = ("zh", "en") if Language.current == "zh" else ("en", "zh")
    if outfit:
        label("One image · 72 × 64 pixels · Transparent PNG recommended", 3, 0, 3, 9, "#b5cbe1")
        for row, code in enumerate(order, 4):
            label("Chinese name" if code == "zh" else "English name", row, 0, color=mint)
            value = (item.chinese_name if code == "zh" else item.english_name) if editing else ""
            names[code] = text_entry(row, 1, value, 2)
        label("Short name (1–3)", 6, 0, color=mint)
        short_name = text_entry(6, 1, item.nick if editing else "")
        allowed = root.register(lambda value: not value or Wardrobe.valid_code(value))
        short_name.configure(validate="key", validatecommand=(allowed, "%P"))
        label("English letters", 6, 2, size=10, color="#b5cbe1")
        label("Enter both names, up to {} characters each.", 7, 0, 3, 10, "#b5cbe1", Wardrobe.NAME_LIMIT)
        label("Team colors", 8, 0, color=mint)
        swatches = []
        colors = item.colors if editing else ((255, 255, 255), (12, 30, 54))
        for i, rgb in enumerate(colors):
            swatch = make_button(root, font=(font[0], 10, "bold"), cursor="hand2", relief="flat")
            swatch.configure(command=lambda button=swatch: choose_color(button))
            swatch.grid(row=8, column=i+1, padx=7, pady=4, sticky="ew")
            set_swatch(swatch, rgb)
            swatches.append(swatch)
        detect_button = make_button(root, text=tr("Detect colors"), command=detect_outfit, font=font,
                                  relief="flat", bg="#244361", fg=white, cursor="hand2",
                                  state=tk.NORMAL if editing else tk.DISABLED, disabledforeground="#91a6ba")
        detect_button.grid(row=9, column=0, padx=7, pady=4, sticky="ew")
        label("Click to edit. The two colors can match.", 9, 1, 2, 9, "#b5cbe1")
    elif star:
        label("Click a preview to change it. Photos fit within 320 × 360 pixels.", 5, 0, 3, 10, "#b5cbe1")
        text = "恢复球星照片" if Language.current == "zh" else "Reset photos"
        make_button(root, text=text, command=reset_photos, font=font, bg="#2044a2", fg=white,
                  relief="flat", cursor="hand2").grid(
            row=11, column=0, sticky="ew", padx=7, pady=(18, 4), ipady=4)
    else:
        label("Click a preview to change it. Photos fit within 320 × 360 pixels.", 5, 0, 3, 10, "#b5cbe1")
        for column, code in enumerate(order):
            label("Chinese name" if code=="zh" else "English name", 6, column, color=mint)
            value = (item.zh_name if code=="zh" else item.name) if editing else ""
            names[code] = text_entry(7, column, value)
        label("Short name (1–3)", 6, 2, color=mint)
        short_name = text_entry(7, 2, item.nick if editing else "")
        allowed = root.register(lambda value: not value or ch.valid_code(value))
        short_name.configure(validate="key", validatecommand=(allowed, "%P"))
        label("Use 1–3 letters or digits for both languages.", 8, 0, 3, 10, "#b5cbe1")
        if not editing:
            label("Enter one or both names, up to 12 characters each.", 9, 0, 3, 10, "#b5cbe1")
        label("Pick a Color", 10, 0)
        color = "#%02x%02x%02x" % item.col if editing else mint
        swatch = make_button(root, bg=color, activebackground=color, relief="flat", cursor="hand2",
                           command=lambda: choose_color(swatch))
        swatch.grid(row=10, column=1, columnspan=2, padx=7, ipady=4, sticky="ew")

    def action_button(column, text, action, bg, span=1, fg=navy):
        make_button(root, text=tr(text), command=action, font=font, bg=bg, fg=fg,
                  relief="flat", cursor="hand2").grid(
            row=11, column=column, columnspan=span, sticky="ew", padx=7, pady=(18, 4), ipady=4)

    if editing:
        if not star:
            action_button(0, delete_label, delete, "#b5233b", fg=white)
        action_button(1, "Cancel", close, white)
        action_button(2, "Save Changes", save, mint)
    else:
        action_button(0, "Cancel", close, white)
        action_button(1, save_label, save, mint, span=2)
    root.bind("<Escape>", lambda event: close())
    root.protocol("WM_DELETE_WINDOW", close)
    root.update_idletasks()
    x = max(0, (root.winfo_screenwidth()-root.winfo_reqwidth()) // 2)
    y = max(0, (root.winfo_screenheight()-root.winfo_reqheight()) // 2)
    root.geometry(f"+{x}+{y}")
    root.deiconify()
    root.lift()
    (buttons[0] if star else names[Language.current]).focus_set()

    def pump():
        nonlocal timer
        pygame.event.pump()
        timer = root.after(50, pump)

    if pygame.display.get_init():
        pump()
    if aqua:
        root.focus_force()
        (buttons[0] if star else names[Language.current]).focus_set()
    root.mainloop()
    if pygame.display.get_init():
        pygame.event.clear([pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.KEYDOWN, pygame.KEYUP])
    return changed
