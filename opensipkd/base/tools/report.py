import importlib
import logging
import ntpath
import os
from platform import python_version
from pyreportjasper import PyReportJasper
from pyramid.httpexceptions import HTTPServiceUnavailable
from opensipkd.base import get_params
from opensipkd.tools import get_random_string
from opensipkd.tools.report import *

log = logging.getLogger(__name__)
log.warning("Opensipkd.base.tools.pbb depreciated use opensipkd.tools.pbb")


db_driver_port = {
    "postgresql": ["postgres", "5432", "org.postgresql.Driver", ],
    "oracle": ["oracle", "1521", "oracle.jdbc.driver.OracleDriver"],

}

def get_root_path():
    _here = os.path.dirname(__file__)
    return _here


def get_logo():
    path = os.path.join(os.path.dirname(get_root_path()), 'static/img')
    return path + "/logo.png", path + "/line.png"

def jasper_compile(input_file):
    jasper = PyReportJasper()
    jasper.config(input_file)
    return jasper.compile(write_jasper=True)


def _ensure_compiled_report(input_file):
    source_path, extension = os.path.splitext(input_file)
    if extension.lower() != ".jrxml":
        return input_file

    compiled_file = source_path + ".jasper"
    if (
        not os.path.isfile(compiled_file)
        or os.stat(input_file).st_mtime_ns > os.stat(compiled_file).st_mtime_ns
    ):
        jasper_compile(input_file)

    return compiled_file


def jasper_db_conn(db_schema=None, dburl="sqlalchemy.url"):
    db = get_params(dburl).split("@")
    db_driver, db_user, db_password = db[0].split(':')
    db_servers, db_name = db[1].split('/')
    # db_user, db_password = db_users.split(":")
    # db_host = db_server
    # if not jdbc_dir:
    #     java_home = os.getenv("JAVA_HOME")
    # jdbc_dir = os.path.join(java_home, 'lib', db_driver_port[db_driver][2])

    if db_servers.find(':') > 1:
        db_host, db_port = db_servers.split(":")
    else:
        db_host = db_servers
        db_port = db_driver_port[db_driver][1]
    jdbc_dir = get_params("jdbc_dir", "")
    jdbc_driver = db_driver_port[db_driver][2]
    db_driver = db_driver_port[db_driver][0]
    log.debug('JDBCDir: %s', jdbc_dir)
    return {
        'driver': db_driver,
        'username': db_user.strip('/'),
        'password': db_password,
        'host': db_host,
        'database': db_name,
        'db_sid': db_name,  # for oracle: added by Tatang
        'schema': db_schema,
        'port': db_port,
        'jdbc_dir': jdbc_dir,
        'jdbc_driver': jdbc_driver,
    }

def check_jvm():
    import jpype
    if not jpype.isJVMStarted():
        raise HTTPServiceUnavailable("Report generator is unavailable (JVM not running).")

    if not jpype.isThreadAttachedToJVM():
        jpype.attachThreadToJVM()


def _resolve_report_input(input_file):
    if not isinstance(input_file, str) or not input_file:
        raise ValueError("input_file must be a non-empty path or module resource")

    if ntpath.splitdrive(input_file)[0] or os.path.exists(input_file):
        return input_file

    module_file, separator, resource_file = input_file.partition(":")
    module_parts = module_file.split(".")
    is_module = (
        separator
        and module_file
        and all(part.isidentifier() for part in module_parts)
    )
    if not is_module:
        return input_file
    if not resource_file:
        raise ValueError("A report resource path is required after the module name")

    module = importlib.import_module(module_file)
    module_path = getattr(module, "__file__", None)
    if not module_path:
        raise ValueError(f"Cannot resolve report resources for module {module_file}")

    return os.path.normpath(
        os.path.join(
            os.path.dirname(module_path),
            resource_file.lstrip("/\\"),
        )
    )


def jasper_export(input_file, output_file=None, schema=None,
                  output_formats=None, dburl="sqlalchemy.url",
                  parameters=None, db_schema=None, report_locale="en_US", use_db=True,
                  out_file=None, jvm_maxmem='1024M'):
    if not output_formats:
        output_formats = ['pdf']
    if not parameters:
        parameters = {}
    check_jvm()

    input_file = _resolve_report_input(input_file)
    input_file = _ensure_compiled_report(input_file)

    log.debug("Input File: %s", input_file)

    if not output_file:
        output_file = get_params("tmp_report", "/tmp")
    
    if out_file:
        log.debug("File name to generate: %s", out_file)
        out_file = os.path.splitext(out_file)[0]
        output_file = os.path.join(output_file, out_file)
    else:
        output_file = os.path.join(output_file, get_random_string(32))

    db_connection = use_db and jasper_db_conn(
        db_schema=db_schema, dburl=dburl) or {}
    
    pyreportjasper = PyReportJasper()
    parameters.update({'python_version': python_version()})
    pyreportjasper.config(
        input_file,
        output_file,
        output_formats=output_formats,
        db_connection=db_connection,
        parameters=parameters,
        locale=report_locale
    )

    pyreportjasper.config.jvm_maxmem = jvm_maxmem

    try:
        log.debug("Input File: %s", input_file)
        pyreportjasper.process_report()
    except Exception as e:
        log.debug("Error occurred: %s", e)
        raise
    output_files = [".".join([output_file, f]) for f in output_formats]
    log.debug("Output Files: %s", output_files)
    return output_files
