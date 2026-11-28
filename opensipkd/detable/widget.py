"""Widget."""

from deform.widget import MappingWidget

_BLANK = ""


class TableWidget(MappingWidget):
    """
    The top-level widget; represents an entire table.

    **Attributes/Arguments**

    template
        The template name used to render the widget.  Default:
        ``detable``.

    """

    template = "detable.pt"
    readonly_template = "detable.pt"
    requirements = (("deform", None),
                    {"js": [
                        # "opensipkd.base:static/v3/js/plugin/datatables/jquery.dataTables.min.js",
                        "opensipkd.base:static/v5/opensipkd/js/datatables.min.js",
                        "opensipkd.base:static/v5/opensipkd/js/datatables.bootstrap5.min.js",
                        # "opensipkd.base:static/v3/js/plugin/datatables/dataTables.colVis.min.js",
                        # "opensipkd.base:static/v3/js/plugin/datatables/dataTables.tableTools.min.js",
                        # "opensipkd.base:static/v3/js/plugin/datatables/dataTables.bootstrap.min.js",
                        # "opensipkd.base:static/v3/js/plugin/datatable-responsive/datatables.responsive.min.js",
                    ],
                    "css":["opensipkd.base:static/v5/opensipkd/css/datatables.bootstrap5.min.css"],
                    })
