import json
import tkinter as tk
from datetime import date

import pytest
from PIL import Image

import certgen.gui as gui
from certgen.mailer import SendLog
from certgen.qr import build_qr_text


@pytest.fixture
def make_app(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    roots = []

    def _make():
        root = tk.Tk()
        root.withdraw()
        roots.append(root)
        return gui.App(root)

    yield _make
    for root in roots:
        root.destroy()


def test_seminar_date_always_opens_as_today(make_app, monkeypatch):
    class FixedDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 14)

    monkeypatch.setattr(gui, "date", FixedDate)
    app = make_app()
    app.title.set("Cloud Basics")
    app.date.set("12-05-2026")
    app._remember()
    again = make_app()
    assert again.title.get() == "Cloud Basics"
    assert again.date.get() == "12-14-2026"


def test_month_day_year_input_preserves_output_folder_and_qr_date(make_app, tmp_path):
    app = make_app()
    app.title.set("Cloud Basics")
    app.venue.set("Makati")
    app.instructor.set("J. Rizal")
    app.date.set("12-05-2026")
    app.out_dir.set(str(tmp_path))
    seminar = app._seminar()
    assert seminar.date == date(2026, 12, 5)
    assert app._folder(seminar) == tmp_path / "2026-12-05_cloud-basics"
    assert "\nDate: December 5, 2026\n" in build_qr_text("Attendance", "Ana", seminar)


@pytest.mark.parametrize("value", ["2026-12-05", "02-30-2026", "13-01-2026"])
def test_invalid_seminar_date_shows_expected_format(make_app, value):
    app = make_app()
    app.title.set("Cloud Basics")
    app.venue.set("Makati")
    app.instructor.set("J. Rizal")
    app.date.set(value)
    with pytest.raises(gui.UserError, match="MM-DD-YYYY"):
        app._seminar()


def test_missing_manifest_message_names_date_and_title(make_app, tmp_path):
    app = make_app()
    app.title.set("Cloud Basics")
    app.venue.set("Makati")
    app.instructor.set("J. Rizal")
    app.date.set("12-06-2026")
    app.out_dir.set(str(tmp_path / "output"))
    with pytest.raises(gui.UserError, match="12-06-2026.*Cloud Basics.*check the seminar date"):
        app._manifest_rows()


def test_app_name_in_window_and_error_dialog(make_app, monkeypatch):
    app = make_app()
    errors = []
    monkeypatch.setattr(gui.messagebox, "showerror", lambda *args: errors.append(args))
    app.btn_preview.invoke()
    name = "Certificate Generator (by theStarkCoder)"
    assert app.root.title() == name
    assert errors == [(name, "Select a valid template first.")]


def test_selected_csv_path_cannot_be_edited_without_loading(make_app, monkeypatch, tmp_path):
    app = make_app()
    path = tmp_path / "attendees.csv"
    path.write_text("Name\nAna\n", encoding="utf-8")
    monkeypatch.setattr(gui.filedialog, "askopenfilename", lambda **_: str(path))
    app.btn_csv.invoke()
    value = app.csv_path
    assert value.get() == str(path)
    widgets = list(app.root.winfo_children())
    while widgets:
        widget = widgets.pop()
        if isinstance(widget, gui.ttk.Entry) and str(widget.cget("textvariable")) == str(value):
            widget.delete(0, "end")
            widget.insert(0, "different-file")
            assert value.get() == str(path)
            break
        widgets.extend(widget.winfo_children())
    else:
        pytest.fail("File selector entry not found")


def test_generate_rereads_csv_edited_after_loading(make_app, monkeypatch, tmp_path, config_file, template_png):
    app = make_app()
    path = tmp_path / "attendees.csv"
    path.write_text("Name\nAna\n", encoding="utf-8")
    monkeypatch.setattr(gui.filedialog, "askopenfilename", lambda **_: str(path))
    app.btn_csv.invoke()
    path.write_text("Name\nBen\n", encoding="utf-8")
    app.config = gui.load_config(config_file, template_png)
    app.title.set("Cloud Basics")
    app.venue.set("Makati")
    app.instructor.set("J. Rizal")
    app.date.set("12-05-2026")
    _, attendees, _ = app._require_inputs()
    assert [a.name for a in attendees.attendees] == ["Ben"]


@pytest.fixture
def catalog_file(tmp_path, config_file, template_png):
    settings = json.loads(config_file.read_text(encoding="utf-8"))
    settings["name"]["font_size"] = 30
    (tmp_path / "second.json").write_text(json.dumps(settings), encoding="utf-8")
    Image.new("RGB", (800, 400), "white").save(tmp_path / "second.png")
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({"templates": [
        {"name": "First", "image": template_png.name, "config": config_file.name},
        {"name": "Second", "image": "second.png", "config": "second.json"},
    ]}), encoding="utf-8")
    return path


def test_template_selection_loads_and_remembers_the_paired_config(make_app, monkeypatch, catalog_file):
    monkeypatch.setattr(gui, "default_catalog_path", lambda: catalog_file, raising=False)
    app = make_app()
    app.template_picker.set("Second")
    app.template_picker.event_generate("<<ComboboxSelected>>")
    app.root.update()
    assert app.config.template_image == (catalog_file.parent / "second.png").resolve()
    assert app.config.image_size == (800, 400)
    assert app.config.name.font_size == 30
    app._remember()
    assert make_app().template_name.get() == "Second"


@pytest.mark.parametrize("problem", ["missing", "invalid_encoding"])
def test_invalid_template_pair_blocks_generation_instead_of_using_previous_config(
    make_app, monkeypatch, catalog_file, problem,
):
    monkeypatch.setattr(gui, "default_catalog_path", lambda: catalog_file, raising=False)
    errors = []
    monkeypatch.setattr(gui.messagebox, "showerror", lambda *args: errors.append(args))
    app = make_app()
    app.template_picker.set("First")
    app.template_picker.event_generate("<<ComboboxSelected>>")
    app.root.update()
    assert app.config is not None
    if problem == "missing":
        (catalog_file.parent / "second.json").unlink()
    else:
        (catalog_file.parent / "second.json").write_bytes(b"\xff")
    app.template_picker.set("Second")
    app.template_picker.event_generate("<<ComboboxSelected>>")
    app.root.update()
    assert errors and "second.json" in errors[0][1]
    assert app.config is None
    with pytest.raises(gui.UserError, match="Select a valid template"):
        app._require_inputs()


def test_reload_templates_reads_updated_catalog(make_app, monkeypatch, catalog_file):
    monkeypatch.setattr(gui, "default_catalog_path", lambda: catalog_file, raising=False)
    app = make_app()
    data = json.loads(catalog_file.read_text(encoding="utf-8"))
    data["templates"].append({"name": "Third", "image": "second.png", "config": "second.json"})
    catalog_file.write_text(json.dumps(data), encoding="utf-8")
    app.btn_reload.invoke()
    assert tuple(app.template_picker.cget("values")) == ("First", "Second", "Third")


def test_uncertain_sends_show_review_instead_of_sending(make_app, monkeypatch, tmp_path):
    app = make_app()
    app.title.set("Cloud Basics")
    app.venue.set("Makati")
    app.instructor.set("J. Rizal")
    app.date.set("12-05-2026")
    app.out_dir.set(str(tmp_path))
    folder = tmp_path / "2026-12-05_cloud-basics"
    folder.mkdir()
    (folder / "manifest.csv").write_text(
        "row,name,email,png,pdf,status,error\n1,Ana,ana@example.com,001_ana.png,,ok,\n",
        encoding="utf-8",
    )
    SendLog(folder).record("Ana", "ana@example.com", folder / "001_ana.png", "sending")
    warnings, workers = [], []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda title, text: warnings.append(text))
    monkeypatch.setattr(gui.messagebox, "showinfo", lambda *args: None)
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda *args: True)
    monkeypatch.setattr(app, "_run", lambda *args: workers.append(args))
    app._do_send_all()
    assert workers == []
    assert len(warnings) == 1
    assert "review" in warnings[0].lower() and "ana@example.com" in warnings[0]


def test_send_method_switch_and_passwords_never_saved(make_app, tmp_path):
    app = make_app()
    app.radio_smtp.invoke()
    assert app.mail_mode.get() == "gmail"  # Disabled while Send emails is off.
    app.email_on.set(True)
    app._set_email_state()
    for mode, shown, hidden in [("smtp", app.smtp_frame, app.gmail_frame),
                                ("gmail", app.gmail_frame, app.smtp_frame),
                                ("smtp", app.smtp_frame, app.gmail_frame)]:
        getattr(app, f"radio_{mode}").invoke()
        app.root.update()
        assert (shown.winfo_manager(), hidden.winfo_manager()) == ("grid", "")
    app.smtp_host.set("smtp.x.com")
    app.smtp_password.set("secret-smtp")
    app.gmail_address.set("me@gmail.com")
    app.gmail_password.set("secret-gmail")
    app._remember()
    saved = next((tmp_path / "appdata").rglob("settings.json")).read_text(encoding="utf-8")
    assert "secret" not in saved
    again = make_app()
    assert (again.mail_mode.get(), again.smtp_host.get(), again.gmail_address.get()) == (
        "smtp", "smtp.x.com", "me@gmail.com")
    assert again.smtp_password.get() == "" and again.gmail_password.get() == ""
