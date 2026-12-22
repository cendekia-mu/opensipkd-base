import csv
import datetime
import decimal
import importlib
from importlib.util import find_spec
import json
import locale
import logging
import os
import re
import shlex
import tempfile
import traceback
from urllib.parse import unquote

# from pkg_resources import resource_filename
from importlib import resources

import deform
from pyramid.config import Configurator
from pyramid.csrf import get_csrf_token, new_csrf_token
from pyramid.events import BeforeRender, NewRequest, NewResponse, subscriber
from pyramid.httpexceptions import HTTPBadRequest, HTTPFound
from pyramid.renderers import JSON
from pyramid.response import Response
from pyramid.security import forget
from pyramid.view import exception_view_config
from pyramid_beaker import session_factory_from_settings
from pyramid_mailer import mailer_factory_from_settings
from sqlalchemy import engine_from_config, or_

import opensipkd
from opensipkd.tools import (
    DefaultTimeZone,
    dmy,
    dmyhms,
    get_ext,
    get_settings,
    thousand,
)

from .models import Route
from .models.base import DBSession
from .models.handlers import LogDBSession
from .models.meta import Base
from .models.users import init_model
from .security import MySecurityPolicy, get_user

# from .models import TABLE_ARGS
# from deform import ZPTRendererFactory, Form
# from deform.widget import default_resource_registry

_logging = logging.getLogger(__name__)

# version 2.0.0 digunakan untuk change default template
# deform_templates = resource_filename('deform', 'templates')
deform_templates = str(resources.files('deform') / 'templates')
path = os.path.dirname(__file__)
path = os.path.join(path, 'widgets', 'templates')
search_path = (path, deform_templates)  # ,
_logging.debug("Templates %s", search_path)
renderer = deform.ZPTRendererFactory(search_path)
deform.Form.set_zpt_renderer(search_path)
deform.Form.default_renderer = renderer
main_title = 'openSIPKD'
titles = {}
static_route = []


def get_params(params, alternate=None, settings=None):
    """
    Digunakan untuk mengambil nilai dari konfigurasi sesuai params yang disebut
    :param params: variable
    :param alternate: default apabila tidak ditemukan data/params
    :param settings: default settings
    :return: value
    contoh penggunaan:
        get_params('devel', False)
    """
    result = None
    if not settings:
        settings = get_settings()
    if settings:
        result = settings.get(params)
    # _logging.debug(
    #     f"get_params: {params}, Alternate: {alternate} Settings: {not settings == None} Result: {result}")
    return result and result.strip() or alternate


def has_modules(module_name, context=None):
    modules = get_params("pyramid.includes").split("\n")
    return module_name in modules


def get_app_name(request):
    return get_params('app_name', 'openSIPKD Application')


def get_menus(request):
    """
    digunakan untuk mengambil daftar menu untuk setiap modul yg sudah diregistrasikan di config key "menus".
    tadinaya akan dibuat didalam method get_modules,
    dikarenakan method get_modules lebih cenderung digunakan untuk meng-load module yang diregistrasikan di config key "modules",
    maka akan lebih aman dipisahkan antara pembacaan module dan menu.
    tetapi jika key "menus" kosong, maka secara default mengambil dari daftar modul.

    result sama dengan result module
    result = {
        url: title
    }
    """

    # settings = get_settings()
    # menus = 'menus' in settings and settings['menus'] and settings['menus'].split(',') or []
    menus = get_params('menus')
    menus = menus and menus.split('\n') or []
    # if not menus:
    #     return get_modules(get_settings())

    result = {}
    for menu in menus:
        if menu.find(',') > -1:
            key, val = menu.strip().split(',', 2)
            key = key.strip().strip('/')
            val = re.sub('[//-]', ' ', val)

        elif menu.find(':') > -1:
            key, val = menu.strip().split(':')
            key = key.strip().strip('/')
            val = re.sub('[//-]', ' ', val)
        elif menu.find('|') > -1:
            key, val = menu.strip().split('|')
            key = request.route_url(key.strip())
            val = val.strip()
        else:
            key = menu.strip()
            val = key.replace('/', '-')
        if key and val:
            result[key] = val.upper()

        # HIDE CORE ##
        # untuk risti
        # if 'group_for_admin' in settings and settings['group_for_admin'] \
        #         and 'core' in menu:
        #     groups = request.user and request.user.groups or None
        #     groupes = []
        #     if groups:
        #         for group in groups:
        #             groupes.append(group.group_name)
        #     admin = settings['group_for_admin'].split(',')
        #     admin_match = 0
        #     for adm in admin:
        #         if adm in groupes:
        #             admin_match += 1
        #     if request.user and request.user.id == 1:
        #         admin_match += 1
        #     if 'core' in result and admin_match == 0:
        #         del result['core']
        # # selain risti
        # elif request.user and request.user.groups:
        #     if not request.has_permission('core'):
        #         if 'core' in result:
        #             del result['core']

    return result


def get_home(request):
    return request.route_url('base-home').strip('/')
    # [:-1]


def get_host(request):
    host = get_params('_host', "")
    return host and host or get_home(request)


def get_title(request):
    route_name = request.matched_route.name
    return titles[route_name]


def get_company(request):
    return get_params('company', 'openSIPKD').upper()


def format_datetime(v):
    if v.time() != datetime.time(0, 0):
        return dmyhms(v)
    else:
        return dmy(v)


def json_renderer():
    json_r = JSON()
    json_r.add_adapter(datetime.datetime, lambda v,
                       request: format_datetime(v))
    json_r.add_adapter(datetime.date, lambda v, request: dmy(v))
    json_r.add_adapter(decimal.Decimal, lambda v, request: str(v))
    return json_r


def json_rpc():
    json_r = JSON()
    json_r.add_adapter(datetime.datetime, lambda v, request: v.isoformat())
    json_r.add_adapter(datetime.date, lambda v, request: v.isoformat())
    json_r.add_adapter(decimal.Decimal, lambda v, request: str(v))
    return json_r


def allow_register(request):
    return BASE_CLASS.allow_register


def google_signin_client_ids(request):
    ids = get_params('google-signin-client-id', '')
    if ids:
        return ids.split('\n')
    else:
        return []


def google_signin_client_id(request):
    ids = google_signin_client_ids(request)
    if ids:
        return ids[0].strip()
    return ''


def get_config(settings):
    session_factory = session_factory_from_settings(settings)
    config = Configurator(settings=settings,
                          root_factory='opensipkd.base.models.users.RootFactory',
                          session_factory=session_factory)
    allow_no_origin = settings.get(
        "allow_no_origin", "false").lower() == 'true'
    config_csrf = settings.get(
        "require_csrf", "false").lower() == 'true'
    config.set_default_csrf_options(
        # require_csrf=False,
        allow_no_origin=allow_no_origin,
        require_csrf=config_csrf,        # Aktifkan validasi otomatis di semua view
        token='csrf_token',       # Nama parameter POST yang dicari
        header='X-CSRF-Token',    # Nama HTTP Header yang dicari
        safe_methods=('GET', 'HEAD', 'OPTIONS', 'TRACE')
                                    )
    config.set_security_policy(
        MySecurityPolicy(
            settings["session.secret"],
            http_only=settings.get("session.httponly", False),
            secure=settings.get("session.secure", False),
            samesite=settings.get("session.samesite", 'Lax')
        )
    )
    config.add_request_method(get_app_name, 'app_name', reify=True)
    config.add_request_method(get_menus, 'menus', reify=True)
    config.add_request_method(get_host, '_host', reify=True)
    config.add_request_method(get_host, 'home', reify=True)
    config.add_request_method(get_title, 'title', reify=True)
    config.add_request_method(get_company, 'company', reify=True)

    config.add_request_method(get_user, 'user', reify=True)
    config.add_request_method(get_departement, 'departement', reify=True)
    config.add_request_method(get_ibukota, 'ibukota', reify=True)
    config.add_request_method(get_address, 'address', reify=True)
    config.add_request_method(get_address2, 'address2', reify=True)

    config.add_request_method(has_modules, 'has_modules', reify=True)
    config.add_request_method(google_signin_client_id,
                              'google_signin_client_id', reify=True)
    config.add_request_method(google_signin_client_ids,
                              'google_signin_client_ids', reify=True)
    config.add_request_method(allow_register, 'allow_register', reify=True)
    #     config.add_request_method(get_modules, 'modules', reify=True)
    #     config.add_request_method(thousand, 'thousand', reify=True)
    #     config.add_request_method(is_devel, 'devel', reify=True)
    #     config.add_request_method(disable_responsive, 'disable_responsive',
    #                               reify=True)
    #     config.add_request_method(_get_ini, 'get_ini', reify=True)
    #     config.add_request_method(get_params, 'get_params', reify=True)
    #     config.add_request_method(get_csrf_token, 'get_csrf_token', reify=True)

    #     # Penambahan Module Auto Generate Menu
    #     # config.add_request_method(get_module_menus, 'get_module_menus', reify=True)
    #     # config.add_request_method(get_module_submenus, 'get_module_submenus', reify=True)

    #     # config.add_translation_dirs('opensipkd.base:locale/')

    #     partner_files = get_params("partner_files", settings=settings,
    #                                alternate="/tmp/partner")
    #     captcha_files = get_params('captcha_files', settings=settings,
    #                                alternate="/tmp/captcha")

    #     if os.sep != '/':
    #         captcha_files = captcha_files.replace('/', '\\')
    #         partner_files = partner_files.replace('/', '\\')

    #     _logging.info(f"Captcha Files: {captcha_files}")
    #     _logging.info(f"Partner Files: {partner_files}")
    #     if not os.path.exists(captcha_files):
    #         os.makedirs(captcha_files)
    #     if not os.path.exists(partner_files):
    #         os.makedirs(partner_files)

    config.add_static_view(
        'static', 'opensipkd.base:static', cache_max_age=3600)
    mobile_static_path = settings.get('mobile_static_path')
    if not mobile_static_path:
        mobi_path = os.path.dirname(opensipkd.base.__file__)
        mobile_static_path = os.path.join(mobi_path, 'static', 'mobile')

    if not os.path.exists(mobile_static_path):
        os.makedirs(mobile_static_path)

    config.add_static_view('mobi', mobile_static_path +
                           os.sep, cache_max_age=3600)
    config.add_static_view('deform_static', 'deform:static/')

    #     config.add_static_view(partner_idcard_url,
    #                            get_id_card_folder("/", settings=settings),
    #                            cache_max_age=3600)

    #     config.add_static_view('captcha', captcha_files)
    #     config.add_static_view('partner/files', partner_files)

    config.add_renderer('csv', 'opensipkd.tools.CSVRenderer')
    config.add_renderer('json', json_renderer())
    config.add_renderer('json_rpc', json_rpc())
    config.registry['mailer'] = mailer_factory_from_settings(settings)

    return config


# def get_schema_for_dialect(engine_dialect_name: str) -> str | None:
#     """Returns 'public' for PostgreSQL or None for Oracle to match native defaults."""
#     if "postgresql" in engine_dialect_name.lower():
#         return "public"
#     return None  # Triggers default user-schema fallback on Oracle


def init_db(settings):
    engine = engine_from_config(
        settings, 'sqlalchemy.',
        # client_encoding='utf8',
        max_identifier_length=30)  # , convert_unicode=True

    # global TABLE_ARGS
    # # Resolve the target schema namespace dynamically based on active engine
    # TABLE_ARGS = dict(extend_existing=True,
    #                   schema=get_schema_for_dialect(engine.dialect.name))

    DBSession.configure(bind=engine)
    LogDBSession.configure(bind=engine)
    Base.metadata.bind = engine
    init_model()


def datetime_output_handler(cursor, name, default_type, size, precision, scale):
    """Intercepts Oracle TSTZ data types and returns them with tzinfo intact."""
    if find_spec("oracledb") is None:
        _logging.debug("oracledb is not installed; using the default output handler")
        return None

    # DB_TYPE_TIMESTAMP_TZ handles Oracle's 'TIMESTAMP WITH TIME ZONE'
    import oracledb
    if default_type == oracledb.DB_TYPE_TIMESTAMP_TZ:
        return cursor.var(oracledb.DB_TYPE_TIMESTAMP_TZ, arraysize=cursor.arraysize, outconverter=lambda v: v)


class CookieFixMiddleware:
    def __init__(self, app):
        self.app = app

    def __call__(self, environ, start_response):
        # 1. Grab the raw header
        cookie_str = environ.get('HTTP_COOKIE', '')

        if cookie_str and '%3A' in cookie_str:
            # 2. Repair the encoded colons manually
            cleaned_cookies = cookie_str.replace('%3A', ':')
            environ['HTTP_COOKIE'] = cleaned_cookies

            # 3. CRUCIAL: Obliterate WebOb's internal parsing memoizations
            # This forces WebOb to re-read the fresh, clean 'HTTP_COOKIE' string
            environ.pop('webob._parsed_cookies', None)
            environ.pop('webob._parsed_cookies_raw', None)

            # Also clear any custom user properties if tracking middleware ran early
            if 'webob.adhoc_attrs' in environ:
                environ['webob.adhoc_attrs'].pop('cookies', None)

        return self.app(environ, start_response)

import jpype
import pyreportjasper

def warmup_jasper(settings):
    """Start the JasperReports JVM once per process.
    Tambahan configurasi di *.ini: 
    jasper.java_home = C:\\Program Files\\Java\\jdk-17.0.2
    jasper.jdbc_dir = %(here)s\\jdbc_drivers
    jasper.jvm_opts = -Xms256m -Xmx512m
    """
    if jpype.isJVMStarted():
        return

    java_home = settings.get("jasper.java_home") or os.environ.get("JAVA_HOME")
    if java_home:
        os.environ["JAVA_HOME"] = java_home.strip()

    jvm_opts = settings.get("jasper.jvm_opts", "-Xms256m -Xmx512m").strip()
    jvm_args = shlex.split(jvm_opts)
    pkg_dir = os.path.dirname(pyreportjasper.__file__)
    libs_dir = os.path.join(pkg_dir, "libs")
    jdbc_dir = settings.get("jasper.jdbc_dir", "").strip()

    # Gabungkan JAR bawaan pyreportjasper dengan folder jdbc_drivers
    classpath = [os.path.join(libs_dir, "*")]
    if jdbc_dir and os.path.isdir(jdbc_dir):
        classpath.append(os.path.join(jdbc_dir, "*"))
    try:
        jpype.startJVM(
            *jvm_args,
            classpath=classpath,
            convertStrings=False,
        )
        _logging.info("JasperReports JVM warmed up successfully.")
    except (jpype.JVMNotFoundException, OSError, RuntimeError) as exc:
        _logging.warning("Java JVM not found; JasperReports disabled: %s", exc)

def main(global_config, **settings):
    """ This function returns a Pyramid WSGI application.
    """
    # default_resource_registry.registry['jquery.maskMoney'] = {
    #     None: {"js": "opensipkd.base:static/jquery/jquery.maskMoney.min.js"}}
    # Menambah security kedalam environment
    warmup_jasper(settings)

    if os.environ.get("SQLALCHEMY_URL"):
        settings["sqlalchemy.url"]=os.environ["SQLALCHEMY_URL"]
    if os.environ.get("SESSION_URL"):
        settings["session.url"] = os.environ["SESSION_URL"]
    if os.environ.get("SESSION_SECRET"):
        settings["session.secret"]=os.environ["SESSION_SECRET"]
                
    if not settings.get('localization', ''):
        settings['localization'] = 'id_ID.UTF-8'

    if settings.get("lib_dir"):
        try:
            import oracledb # pylint: disable=import-outside-toplevel
            oracledb.init_oracle_client(lib_dir=settings.get("lib_dir"))
            oracledb.defaults.outputtypehandler = datetime_output_handler
            _logging.warn("oracledb initialized")
        except ImportError as e:
            _logging.error(str(e))
        except ValueError as e:
            _logging.error(str(e))
        except TypeError as e:
            _logging.error(str(e))
        except Exception as e:
            _logging.error(str(e))

        try:
            import cx_Oracle # pylint: disable=import-outside-toplevel
            cx_Oracle.init_oracle_client(lib_dir=settings.get("lib_dir"))
            # cx_Oracle.defaults.outputtypehandler = datetime_output_handler
            _logging.warn("cx_Oracle initialized")
        except ImportError as e:
            _logging.error(str(e))
        except ValueError as e:
            _logging.error(str(e))
        except TypeError as e:
            _logging.error(str(e))
        except Exception as e:
            _logging.error(str(e))

    locale.setlocale(locale.LC_ALL, settings['localization'])
    if 'timezone' not in settings:
        settings['timezone'] = DefaultTimeZone
    # settings["captcha_files"] = "c:\\tmp\\captcha\\"
    tmp = settings.get("temp_files", tempfile.gettempdir())
    settings["temp_files"] = tmp
    settings['captcha_files'] = os.path.join(tmp, "captcha") + os.sep

    init_db(settings=settings)
    config = get_config(settings=settings)
    routes_file = settings.get("route_files") or "routes.csv"
    BASE_CLASS.route_from_csv(config, filename=routes_file)
    BASE_CLASS.route_from_list(config)
    BASE_CLASS.static_view(config, settings=settings)
    BASE_CLASS.single_device = settings.get(
        "single_device", "false").lower() == "true"
    BASE_CLASS.is_pylpr = settings.get("is_pylpr", "false").lower() == "true"
    config.scan(".")
    # _logging.debug(config)
    app = config.make_wsgi_app()
    app = CookieFixMiddleware(app)  # Must wrap here
    return app


def _add_route(config, route):
    if titles.get(route.get("kode")):
        _logging.warning(f"Route %s sudah ada di titles", route.get('kode'))
        return

    if int(route.get("typ", 0)) in [0, 2]:
        config.add_route(route.get("kode"), route.get("path"))

    elif int(route.get("typ")) == 1:
        config.add_jsonrpc_endpoint(route.get("kode"), route.get("path"),
                                    default_renderer="json_rpc")
    if route.get("nama"):
        titles[route.get("kode")] = route.get("nama")


def _add_view_config(config, paket, route, template_path="views/templates/"):
    _add_route(config, route)
    if not route.get("func_name"):
        func_name = "".join(route.get("kode").split('-')[-1:])
        route["func_name"] = "_".join(["view", func_name])
    file_name = route.get('file_name')
    if not file_name:
        _logging.error("File not found: %s", file_name)
        return
    file_name = f"{paket}.{file_name}"
    attr = f"{route.get('func_name')}"
    try:

        class_name = route.get("class_name", None)
        if not class_name:
            class_name = "Views"

        _views = importlib.import_module(file_name)
        if not hasattr(_views, class_name):
            _logging.error(
                "Class %s not found in %s", class_name, file_name)
            return

        views = getattr(_views, class_name)
        template = route.get("template", "form.pt")
        if not template:
            if route.get("func_name") == "view_list":
                template = "list.pt"
            elif route.get("func_name") == "view_act":
                template = "json"
            else:
                template = "form.pt"

        if template != "json":
            template = template_path + template

        params = dict(attr=f"{attr}",
                      route_name=route.get("kode"),
                      renderer=template)

        if route.get("permission"):
            params["permission"] = route.get("permission")
        if route.get("csrf"):
            params["require_csrf"] = True
        if route.get("request_method"):
            params["request_method"] = route.get("request_method")
        if route.get("typ") == 2:
            params.pop("attr", None)
            params.pop("renderer", None)
            config.add_view(views.as_view(), **params)
        else:
            config.add_view(views, **params)

    except Exception as e:
        # traceback.print_exc()
        _logging.error("Add View Config :%s Kode %s", route["kode"], str(e))


@subscriber(NewRequest)
def add_cors_headers_response_callback(event):
    def cors_headers(request, response):
        # _logging.warning("request headers %s", dict(request.headers))
        # _logging.warning("request session headers %s",
        #                  request.session._headers)
        # _logging.warning("request post data %s",
        #                  request.POST)
        # pass
        origin = request.headers.get("Origin", None)
        allowed_origin = get_params("allowed_origin", None)
        if allowed_origin:
            if origin not in allowed_origin.split('\n'):
                origin = "null"

        headers = {
            'Access-Control-Allow-Methods': '*',
            'Access-Control-Allow-Headers': '*',
            'Access-Control-Allow-Origin': "*",
            # 'Access-Control-Allow-Methods': 'POST,GET,DELETE,PUT,OPTIONS',
            # 'Access-Control-Allow-Headers': 'Origin, Content-Type, Accept, Authorization',
            # 'Access-Control-Max-Age': '1728000',
        }
        # _logging.info(f"{origin} {request.is_xhr}")
        # response.headers.update(
        # {'Access-Control-Allow-Credential': 'true',
        #  'Access-Control-Allow-Origin': "*"}
        # )
        # if origin:
        #     headers['Access-Control-Allow-Origin'] = origin
        # else:
        #     headers['Access-Control-Allow-Origin'] = "*"
        # if 'Access-Control-Allow-Credentials' not in headers:
        #     headers['Access-Control-Allow-Credentials'] = 'true'

        # _logging.debug(f"Headers: {headers}")
        response.headers.update(headers)
        # _logging.debug(response.headers)

    event.request.add_response_callback(cors_headers)


@subscriber(NewRequest)
def check_single_device_session(event):
    request = event.request
    user = request.user
    if BASE_CLASS.single_device and user and not user.multi_device:
        if user.session_id != request.session.id:
            request.session.invalidate()
            request.session.flash(
                "Sesi Anda telah berakhir karena login dari perangkat lain.", "error")
            raise HTTPFound(location=request.route_url(
                'base-login'), headers=forget(request))


@subscriber(BeforeRender)
def add_global_render(event):
    event['has_permission'] = has_permission_
    event['get_base_menus'] = BASE_CLASS.get_menus
    event['has_modules'] = has_modules
    event['get_params'] = get_params_

    #     event['urlencode'] = urlencode
    #     event['quote_plus'] = quote_plus
    #     event['quote'] = quote
    #     event['money'] = money
    #     event['should_int'] = should_int
    event['thousand'] = thousand
    #     event['as_timezone'] = as_timezone
    #     event['split'] = split
    #     event['allow_register'] = allow_register
    #     event['change_unit'] = change_unit
    #     event['get_urls'] = get_urls
    #     event['get_csrf_token'] = get_csrf_token

    #     # event['get_params'] = get_params
    #     # event['get_module_menus'] = get_module_menus
    #     # event['get_module_submenus'] = get_module_submenus


# @subscriber(NewResponse)
# def add_csrf_headers(event):
#     request = event.request
#     csrf = get_csrf_token(request)
#     if not csrf:
#         csrf = new_csrf_token(request)
#     event.response.headers['X-CSRF-Token'] = csrf

class BaseApp:
    def __init__(self):
        self.menus = []
        self.temp_files = ""
        self.captcha_files = ""
        self.partner_doc = ""
        self.allow_register = 0
        self.reg_form = ""
        self.reg_id_card = 0
        self.reg_captcha = 0
        self.login_tpl = ""
        self.login_captcha = 0
        self.base_dir = os.path.split(__file__)[0]
        self.reg_nip = 0
        self.single_device = "false"
        self.is_pylpr = False
        self.wsp_url = ""
        self.wsp_client_id = ""
        self.wsp_client_key = ""

    def get_route_file(self, filename="routes.csv"):
        fullpath = os.path.join(self.base_dir, 'scripts', 'data', filename)
        return open(fullpath, encoding="utf-8")

    def static_view(self, config, settings=None):
        settings = settings or config.registry.settings
        # if not settings:
        #     settings = get_settings()
        self.temp_files = settings.get("temp_files")
        if not os.path.exists(self.temp_files):
            os.makedirs(self.temp_files)

        self.captcha_files = settings.get("captcha_files")
        if not os.path.exists(self.captcha_files):
            os.makedirs(self.captcha_files)

        self.partner_doc = get_params(
            "partner_doc",
            os.path.join(self.temp_files, 'docs', 'partner'),
            settings=settings)+os.sep
        if not os.path.exists(self.partner_doc):
            os.makedirs(self.partner_doc)
        config.add_static_view(
            'docs/partner', self.partner_doc, cache_max_age=0)

        # Registrasi
        self.allow_register = get_params(
            "allow_register", 0, settings=settings)
        self.reg_form = get_params("reg_form", 'base-register')
        self.reg_id_card = get_params(
            "reg_id_card", 0, settings=settings)
        self.reg_nip = int(settings.get("reg_nip", 0))
        self.reg_captcha = get_params(
            "reg_captcha", 0, settings=settings)
        self.captcha_files = os.path.join(self.temp_files, "captcha")+os.sep

        if not os.path.exists(self.captcha_files):
            os.makedirs(self.captcha_files)
        config.add_static_view(
            'captcha', self.captcha_files, cache_max_age=0)

        self.login_tpl = get_params("login_tpl", "", settings=settings)
        self.login_captcha = int(get_params(
            "login_captcha", 0, settings=settings))
        self.wsp_url = settings.get("wsp_url", "")
        self.wsp_client_id = settings.get("wsp_client_id", "")
        self.wsp_client_key = settings.get("wsp_client_key", "")

    def add_menu(self, config, route_menus, parent=None, paket="opensipkd.base.views",
                 template_path="views/templates/"):
        route_names = []
        for route in route_menus:
            # if not int(route.get("status", 0)):
            # continue

            route["route_name"] = [route["kode"]]
            route["permission"] = route.get("permission", "")
            route["icon"] = route.get("icon", None)
            route_typ = route.get("typ", 0) or route.get("type", 0) or 0
            if route_typ == "" or route_typ == None:
                route_typ = 0
            else:
                route_typ = int(route_typ)

            route["typ"] = route_typ
            is_menu = route.get("is_menu", 0)
            route["is_menu"] = is_menu and int(is_menu) or 0

            url_path = route.get("path", None)
            if not url_path:
                path_split = route.get("kode").split("-")
                path_last = path_split[len(path_split) - 1]
                if path_last in ["edit", "view", "delete"]:
                    apath = "/".join(path_split[:-1])
                    apath += "/{id}/"+path_last
                elif path_last in ["act"]:
                    apath = "/".join(path_split[:-1])
                    apath += "/{act}/"+path_last
                else:
                    apath = "/".join(path_split)
                url_path = '/'+apath

            route["path"] = url_path

            children = route.get("children", [])
            route["children"] = []
            if route.get("file_name"):
                _add_view_config(config, paket, route, template_path=template_path)
            elif route["path"] != "#":
                _add_route(config, route)

            if route.get("is_menu", None):
                if not parent:
                    self.menus.append(route)
                else:
                    parent["children"].append(route)
            route_names.append(route["kode"])
            if children:
                route["route_name"].extend(
                    self.add_menu(config, children, route, paket,
                                  template_path=template_path)
                )
                route_names.extend(route["route_name"])
        return route_names

    def route_children(self, parent, row):
        for p in parent:
            parent_id = row.get("parent_id") or row.get(
                "parent_id/routes.kode")
            if p["kode"] == parent_id:
                p["children"].append(row)
            else:
                if p["children"]:
                    self.route_children(p["children"], row)

    def route_from_csv_(self, config, paket="opensipkd.base.views", rows=None, template_path="views/templates/"):
        new_routes = []
        for row in rows:
            status = row.get("status", 0) or 0
            if not row["kode"] or not int(status):
                continue

            status = int(status)
            row["children"] = []
            parent_id = row.get("parent_id") or row.get("parent_id/routes.kode")
            if parent_id:
                self.route_children(new_routes, row)
            else:
                new_routes.append(row)

        _logging.info("Paket %s ada %s menus", paket, len(new_routes))
        self.add_menu(config, new_routes, None, paket,
                      template_path=template_path)

    def route_from_csv(self, config, paket="opensipkd.base.views", filename="routes.csv",
                       template_path="views/templates/"):
        _logging.debug("Loading %s with views %s routes from %s", paket, template_path, filename)
        fullpath = os.path.join(self.base_dir, 'scripts', 'data', filename)
        if get_ext(filename) == ".csv":
            with open(fullpath, encoding="utf-8") as f:
                rows = csv.DictReader(f, skipinitialspace=True)
                self.route_from_csv_(
                    config, paket, rows=rows, template_path=template_path)

        else:
            import xlsx_dict_reader
            from openpyxl import load_workbook
            wb = load_workbook(fullpath, data_only=True)
            ws = wb.active
            rows = xlsx_dict_reader.DictReader(ws)  # skip_blank=True
            self.route_from_csv_(config, paket, rows=rows,
                                 template_path=template_path)

        # with self.get_route_file(filename) as f:

        #     rows = csv.DictReader(f)

        #     new_routes = []
        #     for row in rows:
        #         status = row.get("status", 0)
        #         if not row["kode"] or not int(status):
        #             continue

        #         status = int(status)
        #         row["children"] = []
        #         parent_id = row.get("parent_id") or row.get("parent_id/routes.kode")
        #         if parent_id:
        #             self.route_children(new_routes, row)
        #         else:
        #             new_routes.append(row)

        #     self.add_menu(config, new_routes, None, paket)

    def route_from_list(self, config, routs=[], paket="opensipkd.base.views"):
        new_routes = []
        for route in routs:
            d = {"kode": route[0],
                 "path": route[1],
                 "nama": route[2],
                 "typ": len(route) > 4 and route[4] or 0
                 }
            new_routes.append(d)

        self.add_menu(config, new_routes, paket)

    def get_menus(self):
        # _logging.debug(f"Menus: {self.menus}")
        return self.menus


BASE_CLASS = BaseApp()
# https://groups.google.com/forum/#!topic/pylons-discuss/QIj4G82j04c


def has_permission_(request, perm_names, context=None):
    # _logging.debug(f"Has Permission: {perm_names} Context: {context}")
    if not perm_names:
        return True
    if isinstance(perm_names, str):
        perm_names = [perm_names]
    for perm_name in perm_names:
        if request.has_permission(perm_name, context):
            return True


def get_params_(params, alternate=None, settings=None):
    return get_params(params, alternate, settings)

# def get_urls(url):
#     home = get_params('_host', "")
#     if home:
#         urls = url.split(":")
#         homes = home.split(":")
#         if len(urls) > 1:
#             if urls[0] != homes[0]:
#                 return ":".join([homes[0], ":".join(urls[1:])])
#         else:
#             return home + url
#     return url


# Depreciated modules
def _set_routes1(config, app_id):
    """Compatibility
    """
    q = DBSession.query(Route).filter(Route.path != None,
                                      Route.module == None, Route.status == 1)
    if not app_id:
        q.filter(or_(Route.app_id == 0, None == Route.app_id))
    else:
        q.filter(Route.app_id == app_id)
    for route in q:
        if route.type == 0:
            config.add_route(route.kode, route.path)
            if route.nama:
                titles[route.kode] = route.nama
        elif route.type == 1:
            config.add_jsonrpc_endpoint(route.kode, route.path,
                                        default_renderer="json_rpc")


def _set_routes2(config, module="base"):
    """Compatibility
    """
    q = DBSession.query(Route).filter(
        Route.module == module, Route.status == 1)
    for route in q:
        if route.type == 0:
            config.add_route(route.kode, route.path)
            if route.nama:
                titles[route.kode] = route.nama
        elif route.type == 1:
            config.add_jsonrpc_endpoint(
                route.kode, route.path, default_renderer="json_rpc")
    return q


def set_routes(config, app_id=None):
    """Compatibility
    """
    if app_id and isinstance(app_id, str):
        return _set_routes2(config, app_id)
    else:
        return _set_routes1(config, app_id)


@exception_view_config(HTTPBadRequest)
def bad_request_view(exc, request):
    _logging.error(f"Bad Request: {exc} from {request.url}")
    if request.matched_route.name == 'base-login':
        # Bersihkan sesi autentikasi (logout)
        headers = forget(request)

        # Arahkan ulang ke halaman login (misalnya route 'login')
        request.session.flash(
            "Permintaan tidak valid. Silakan ulangi kembali. atau origin tidak diizinkan.", "error")
        referrer = request.route_url('base-login')
        response = HTTPFound(location=referrer)
        response.headers.extend(headers)
        return response
    elif request.is_xhr:
        payload = {
            "status": "error",
            "message": exc.detail or str(exc)
        }
        return Response(
            json_body=payload,
            status=400,
            content_type='application/json'
        )

    return exc

from .depreciated_base import *
