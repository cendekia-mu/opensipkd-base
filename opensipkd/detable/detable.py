"""DataTables field and button configuration."""
# Standard Library
import json
import logging
import re

import colander
from deform import field

# import deform
from deform import widget as deform_widget  # compat, 

from . import widget

log = logging.getLogger(__name__)

sequence_types = (
        list,
        tuple,
        range,
    )
class DeTable(field.Field):
    """Render a schema as a DataTable.

    ``action`` is the base URL for table and row actions. ``buttons`` may
    contain names or :class:`Button` instances. Use a distinct ``tableid``
    for each table on a page. ``pageLength`` is a positive integer or -1
    for all rows; saved table state can override it. String columns default
    to left alignment unless an alignment is specified.
    Built-in table scripts do not require jQuery. JavaScript supplied via
    ``new_buttons`` or ``html_buttons`` is used as provided and may still
    depend on jQuery. Other keywords are passed to ``deform.Field``.
    """

    css_class = "deform"  # bw compat only; pass a widget to override

    def __init__(
            self,
            schema,
            action,
            action_suffix='/grid/act',
            buttons=(),
            tableid="detable",
            sorts='true',
            filters='true',
            paginates='true',
            params="",
            server_side=True,
            state_save=True,
            data=None,
            allow_edit=False,
            allow_delete=False,
            allow_view=True,
            allow_post=False,
            allow_unpost=False,
            allow_check=False,
            check_field=False,
            check_value=False,
            check_sum=False,
            check_sum_field="",
            filter_columns=False,
            scroll_x=False,
            scroll_y=False,
            list_paging=True,
            list_info=True,
            pageLength=25,
            **kw
    ):
        if not isinstance(pageLength, int) or isinstance(pageLength, bool):
            raise TypeError("pageLength must be an integer")
        if pageLength != -1 and pageLength < 1:
            raise ValueError("pageLength must be positive or -1")
        kw.pop("parent", None)
        super().__init__(schema, **kw)
        self.request = kw.get("request")
        self.rows = kw.get("rows")
        self.action = action
        self.tableid = tableid
        self.data = [] if data is None else data
        self.data_json = (
            json.dumps(self.data).replace("<", "\\u003c")
            if not server_side else "[]"
        )
        self._action_flags = {
            "view": allow_view,
            "edit": allow_edit,
            "delete": allow_delete,
            "post": allow_post,
            "unpost": allow_unpost,
        }
        self.allow_edit = json.dumps(allow_edit)
        self.allow_delete = json.dumps(allow_delete)
        self.allow_view = json.dumps(allow_view)
        self.allow_post = json.dumps(allow_post)
        self.allow_unpost = json.dumps(allow_unpost)
        self.allow_check = json.dumps(allow_check)
        self.check_field = json.dumps(check_field)
        self.check_value = json.dumps(check_value)
        self.check_sum = json.dumps(check_sum)
        self.check_sum_field = json.dumps(check_sum_field)
        self.filter_columns = filter_columns
        self.scroll_x = json.dumps(scroll_x)
        self.scroll_y = json.dumps(scroll_y)
        self.paging = json.dumps(list_paging)
        self.list_info = json.dumps(list_info)
        self.pageLength = pageLength
        page_lengths = sorted({10, 25, 50, 100, pageLength} - {-1})
        if pageLength == -1:
            page_lengths.append(-1)
        self.length_menu = json.dumps([
            page_lengths,
            ["Semua" if length == -1 else length for length in page_lengths],
        ])

        # self.widget = None
        # Button yang dikirim sebagai tambahan
        html_buttons = kw.get("html_buttons", None)
        new_buttons = kw.get("new_buttons") or {}
        action_suffix = f"{action_suffix}{params}"

        close_url = self.action
        if close_url[:4] != "http":
            close_url = self.action.split("/")
            close_url = "/".join(close_url[:-1])
            close_url.replace(":/", "://")
        params = params and f"?{params}" or "?"
        dict_buttons = {
            "close": "{window.location = '" + close_url + "'; return false;}",
            "add": "{window.location = o%sUri+'/add%s';}" % (tableid, params),
            "edit": """{
                if (m%sID) window.location = o%sUri+'/'+m%sID+'/edit%s';
                else alert('Pilih Baris');
                }""" % (tableid, tableid, tableid, params),
            "view": "{window.location = o%sUri+'/'+m%sID+'/view%s';}" % (
                tableid, tableid, params),
            "delete": not allow_check and "{window.location = o%sUri+'/'+m%sID+'/delete%s';}" % (
                tableid, tableid, params) or
            """{
                        var cnt = m%sCheckList.length;
                        if (cnt > 0){
                        if (confirm('Menghapus '+cnt+' data, pastikan data yang dipilih sudah benar!')){
                            ids = m%sCheckList.join(',');
                            window.location = o%sUri+'/all/delete?ids='+ids;
                        };
                        }else{ alert('Pilih Baris'); }

                        event.stopPropagation();
                    }""" % (tableid, tableid, tableid),
            "csv": """{
                params = o%s.ajax.params();
                paramString = serializeTableParams(params);
                console.log(params);
                window.location = o%sUri+'/csv/act%s&'+paramString;}
            """ % (
                tableid, tableid, params),

            "csv2": """{
                params = o%s.ajax.params();
                paramString = serializeTableParams(params);
                console.log(params);
                window.location = o%sUri+'/csv2/act%s&'+paramString;}
            """ % (
                tableid, tableid, params),
            "xls": """{
                params = o%s.ajax.params();
                paramString = serializeTableParams(params);
                console.log(params);
                window.location = o%sUri+'/xls/act%s&'+paramString;}
            """ % (
                tableid, tableid, params),
            "pdf": "{window.open(o%sUri+'/pdf/act%s');}" % (tableid, params),
            "upload": "{window.location = o%sUri+'/upload%s';}" % (
                tableid, params),
        }

        self._build_buttons(
            buttons, new_buttons, html_buttons, dict_buttons, params, filter_columns
        )

        table_widget = getattr(schema, "widget", None)
        if table_widget is None:
            table_widget = widget.TableWidget()

        self.widget = table_widget
        self.server_side = json.dumps(server_side)
        columns = []
        headers = []
        filter_forms = []
        self.filter_scripts = ""
        for field_index, column in enumerate(schema):
            columns.append(self._column_config(column))
            headers.append(column.title)
            if filter_columns and getattr(column, "searchable", False):
                filter_forms.append(self.get_filter_form(column, field_index))
            self.filter_scripts = self.get_filter_scripts(column)

        self.filter_form = "".join(filter_forms)
        self.headers = headers
        self.head = headers
        self.columns = json.dumps(columns)
        self.columns = self.columns.replace('"<script>', "").replace(
            '</script>"', "").replace("\n", "")
        self.url = action
        self.url_suffix = action_suffix
        self.sorts = sorts
        self.paginates = paginates
        self.filters = filters
        self.state_save = json.dumps(state_save)

    def _column_config(self, column):
        config = {"data": column.name}
        for attribute, key in (
            ("width", "width"),
            ("aligned", "className"),
            ("searchable", "searchable"),
            ("visible", "visible"),
            ("orderable", "orderable"),
            ("url", "url"),
            ("search_method", "search_method"),
        ):
            if hasattr(column, attribute):
                config[key] = getattr(column, attribute)
        config["action"] = getattr(column, "action", True)

        if isinstance(column.widget, deform_widget.HiddenWidget):
            config["visible"] = False
        elif isinstance(column.widget, deform_widget.CheckboxWidget):
            config.update(self.widget_checkbox(column))
        elif isinstance(column.widget, deform_widget.SelectWidget):
            config.update(self.widget_select(column))
        else:
            config["wg_checkbox"] = False
            config["wg_select"] = False

        if hasattr(column, "url"):
            config["render"] = """
                    function(data){
                        let result = "No Data"
                        if (data != null)
                            result = '<a href="' + url + data + '" target="_blank">Link</a>&nbsp;';
                        return result;
                    }"""
        if column.name == "id" and self.action:
            if not config.get("orderable"):
                config["orderable"] = True
            config["width"] = getattr(column, "width", None) or "30pt"
            config["className"] = "text-center"
            config["visible"] = True
            config["render"] = """
                function (id) {
                    return %s;
                    }
                """ % self.action_url(column)

        thousand = getattr(column, "thousand", None) or None
        separator = thousand and thousand.get("separator") or ","
        decimal = thousand and thousand.get("decimal") or "."
        point = thousand and thousand.get("point", 0) or 0
        point = thousand and thousand.get("precision", point) or point
        currency = thousand and thousand.get("currency") or ""
        if not config.get("className") and isinstance(column.typ, colander.String):
            config["className"] = "dt-left"
        if thousand or isinstance(column.typ, (colander.Float, colander.Integer)):
            config["render"] = (
                f"<script>DataTable.render.number( '{separator}', "
                f"'{decimal}', {point}, '{currency}' )</script>"
            )
            config.setdefault("className", "text-right")

        return config

    def _build_buttons(
        self, buttons, new_buttons, html_buttons, button_actions, params, filter_columns
    ):
        tableid = self.tableid
        buttons = list(buttons)
        for name, config in new_buttons.items():
            buttons.append(config["obj"])
            button_actions[name] = (
                "{" + config["js"].format(tableid=tableid, params=params) + "}"
            )

        header_buttons = []
        scripts = []
        for button in buttons:
            if isinstance(button, str):
                button = Button(button)
            header_buttons.append(
                f"""<button
                    id="{tableid}{button.name}"
                    name="{button.name}"
                    type="{button.type}"
                    class="btn {button.css_class}">
                        {button.title} </button>\n
                    """
            )
            action = button_actions.get(button.name)
            if not action:
                action = f"{{window.location = o{tableid}Uri+'/{button.name}';}}"
            scripts.append(
                f'document.getElementById({json.dumps(tableid + button.name)})'
                f'.addEventListener("click", function (event){action});'
            )

        for html_button in html_buttons or ():
            header_buttons.append(html_button["obj"])
            scripts.append(html_button["js"])

        if filter_columns:
            header_buttons.insert(
                0,
                f"""<a href="#{tableid}-form-filter"
                    data-bs-toggle="collapse"
                    class="btn btn-warning dropdown">Filters</a>""",
            )

        self.buttons = "','".join(header_buttons).replace("\n", "").replace(";", ";\n")
        self.edit_buttons = ""
        self.scripts = "".join(scripts).replace(";", ";\n")

    def widget_checkbox(self, column):
        d = {}
        d["wg_checkbox"] = True
        d["wg_checkbox_val"] = [column.widget.true_val, column.widget.false_val]
        d["className"] = "text-center"
        d["width"] = "30pt"
        # d["render"] = """
        #   function(value){
        #     if (typeof value == = "string" & & value.length > 0)
        #         return render_checkbox(value)
        #     if (["", false, 0, null].indexOf(value) === -1)
        #         return render_checkbox(true);
        #
        #     return render_checkbox(false);
        #   }"""

        return d

    def widget_select(self, column):
        d = {}
        d["wg_select"] = True
        d["wg_select_val"] = type(column.widget.values) == list and dict(
            column.widget.values) or column.widget.values
        if column.widget.values:
            for val in column.widget.values:
                if hasattr(column, f"color_{val}"):
                    d[f"color_{val}"] = getattr(column, f"color_{val}")
        return d

    def action_url(self, f):
        links = []
        for action, icon, title in (
            ("view", "eye", "View"),
            ("edit", "edit", "Edit"),
            ("delete", "trash", "Delete"),
            ("post", "signs-post", "Post"),
            ("unpost", "delete-left", "Unpost"),
        ):
            if self._action_flags[action]:
                links.append(
                    f"""'<a href="{self.action}/' + id + '/{action}">"""
                    f"""<i class="fas fa-{icon}" aria-hidden="true" """
                    f"""title="{title}"></i></a>'"""
                )
        return " + ".join(links) or "''"

    def get_filter_form(self, f, field_index):
        # field_index -= 1
        html = ""
        col_id = f"{self.tableid}-{f.name}"
        txt = f'id="{col_id}" data-index={field_index} '
        html += '<div class="mb-3">'
        if isinstance(f.widget, deform_widget.CheckboxWidget):
            wg_check_val = [f.widget.true_val, f.widget.false_val]
            radio_val = [["", f'Semua {f.title}'], [wg_check_val[0],
                                         'Aktif'], [wg_check_val[1], 'Pasif']]
            html += '<label class="" for="' + col_id + '">' + f.title + '</label>'
            html += '<div class="input-group" id="' + col_id + '">'
            for rdo in range(len(radio_val)):
                # selected = (col_val == = radioVal[rdo][0]) ? "checked": "";
                log.debug(f"{rdo}, {radio_val[rdo]}")
                txt = f'id="{col_id}-{radio_val[rdo][0]}" value="{radio_val[rdo][0]}" '
                txt += f'class="{self.tableid}-control-filter" data-index="{field_index}" '
                txt += f'name="{col_id}" '
                html += '<label class="radio-inline">'
                html += f'<input type="radio" {txt}/>'
                html += f'<label for="{col_id}-{radio_val[rdo][0]}">'
                html += f'{radio_val[rdo][1]}</label>'
                html += '</label>'
            html += '</div>'
        elif isinstance(f.widget, deform_widget.SelectWidget):
            wg_select_val = f.widget.values
            html += f'<select class="form-select {self.tableid}-control-filter"'
            html += f'aria-label="{f.title}" {txt}/>'
            html += f'<option value="">Semua {f.title}</option>'
            if type(wg_select_val) == list:
                wg_select_val = dict(wg_select_val)

            for key in wg_select_val:
                html += f'<option value="{key}">{wg_select_val[key]}</option>'
            html += '</select>'

        elif isinstance(f.typ, colander.Date):
            search_method = getattr(f, "search_method", None)
            if search_method == "date":
                html += f'<label class="form-label" style="font-size:12px">{f.title}</label>'
                html += f'<input type="date" class="form-control {self.tableid}-control-filter"'
                html += f'{txt}/>'
            else:
                # html += f'<div class="mb-3" {txt}>'
                html += f'<label class="form-label" style="font-size:12px">{f.title}</label>'
                html += '<div class="input-group input-daterange" style="padding: 3px 0px 7px !important;">'
                html += f'<input type="date" class="form-control {self.tableid}-control-filter hasDatePicker"'
                html += f'data-index={field_index} placeholder="{f.title} Awal"'
                html += f'name="{col_id}" id="{col_id}-min"/>'
                html += '<div class="input-group-text">-</div>'
                html += f'<input type="date" class="form-control {self.tableid}-control-filter hasDatePicker"'
                html += f'data-index={field_index} placeholder="{f.title} Akhir" '
                html += f'name="{col_id}" id="{col_id}-max" /></span>'
                html += '</div>'
                # html += '</div>'
        elif getattr(f, "search_method", None) == "yadcf_range_number":
            html += f'<div class="form-group" {txt}>'
            html += f'<label class="form-label" style="font-size:12px">{f.title}</label>'
            html += '<div class="input-group" style="padding: 3px 0px 7px !important;">'
            html += f'<input type="number" class="form-control {self.tableid}-control-filter"'
            html += f'data-index={field_index} placeholder="{f.title} Min" '
            html += f'name="{col_id}" id="{col_id}-min"/>'
            html += '<div class="input-group-addon">-</div>'
            html += f'<input type="number" class="form-control {self.tableid}-control-filter"'
            html += f'data-index={field_index} placeholder="{f.title} Max" '
            html += f'name="{col_id}" id="{col_id}-max" /></span>'
            html += '</div>'
            html += '</div>'

        else:
            html += f'<input type="text" class="form-control {self.tableid}-control-filter"'
            html += f'placeholder="{f.title}" {txt}/>'
        html += '</div>'
        return html

    def get_filter_scripts(self, f):
        return ""


class Button:
    """Button configuration accepted by :class:`DeTable`.

    The default name is ``view`` and the default type is ``button``.
    Unless provided, ``title`` is the capitalized name and ``oid`` is
    generated from it.
    """

    def __init__(
            self,
            name="view",
            oid=None,
            title=None,
            typ="button",
            css_class=None,
            icon=None,
            attributes=None,
            disabled=None
    ):
        if attributes is None:
            attributes = {}
        if title is None:
            title = name.capitalize()

        name = re.sub(r"\s", "_", name)
        self.oid = f"detable_btn_{name}" if oid is None else oid

        self.name = name
        self.title = title
        self.type = typ
        self.disabled = disabled
        self.css_class = css_class
        self.icon = icon
        self.attributes = attributes
