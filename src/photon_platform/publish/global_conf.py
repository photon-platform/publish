"""A global, reusable configuration file for Sphinx documentation."""
import os
import sys
import tomllib
from datetime import datetime

_directives_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), 'directives'))
if _directives_dir not in sys.path:
    sys.path.append(_directives_dir)

html_context = {}


def _sister_base_url(target_org: str, sister_repo: str) -> str:
    """Resolve canonical published base URL for an org sister repository."""
    if sister_repo == "geometor.com":
        return "https://geometor.com"
    if sister_repo == f"{target_org}.github.io":
        return f"https://{target_org}.github.io"
    return f"https://{target_org}.github.io/{sister_repo}"


def register_sisters(*repos: str, org: str | None = None) -> None:
    """Register sister repositories in `intersphinx_mapping` (local-first + HTTPS fallback).

    Because `publish` automatically derives `cards.json` right beside each site's
    `objects.inv`, calling `register_sisters("aristotle", "aquinas", "catalog")` in
    `docsrc/conf.py` enables both Sphinx cross-references and federated `.. card::` /
    `.. collection::` embeds with zero duplicate configuration.
    """
    caller_globals = sys._getframe(1).f_globals
    target_org = org or caller_globals.get("org") or globals().get("org") or "geometor"
    current_repo = caller_globals.get("repo") or globals().get("repo") or ""
    base_root = project_root or os.getcwd()
    mapping = caller_globals.get("intersphinx_mapping")
    if mapping is None:
        mapping = globals().get("intersphinx_mapping")
    if mapping is None:
        return

    for spec in repos:
        if not spec:
            continue
        if ":" in spec:
            alias, sister_repo = spec.split(":", 1)
        else:
            alias, sister_repo = spec, spec
        if sister_repo == current_repo:
            mapping.pop(alias, None)
            continue
        base_url = _sister_base_url(target_org, sister_repo)
        local_inv = os.path.abspath(
            os.path.join(base_root, "..", sister_repo, "docs", "objects.inv")
        )
        if os.path.isfile(local_inv):
            mapping[alias] = (base_url, (local_inv, None))
        else:
            mapping[alias] = (base_url, None)


def setup_globals(org: str, org_name: str, repo: str, repo_name: str) -> None:
    """Set up global variables for the Sphinx configuration.

    Args:
        org: The GitHub organization or username.
        org_name: The display name of the organization.
        repo: The GitHub repository name.
        repo_name: The display name of the repository.

    """
    caller_globals = sys._getframe(1).f_globals
    existing_version = caller_globals.get("version") or globals().get("version") or ""
    existing_release = caller_globals.get("release") or existing_version

    config_updates = {
        "org": org,
        "org_name": org_name,
        "repo": repo,
        "repo_name": repo_name,
        "blog_title": f"{org_name} • {repo_name}",
        "html_title": f"{org_name} • {repo_name}",
        "project": f"{org_name} • {repo_name}",
        "version": existing_version,
        "release": existing_release,
        "copyright": f"{year}, {org_name}",
        "author": org_name,
        "blog_baseurl": f"https://{org}.github.io/{repo}",
        "html_base_url": f"https://{org}.github.io/{repo}",
        "html_baseurl": f"https://{org}.github.io/{repo}",
        "blog_authors": {"phi": ("phi ARCHITECT", None)},
    }
    globals().update(config_updates)
    caller_globals.update(config_updates)

    # Register core sister inventories with local-first fallback (zero network when built locally)
    base_root = project_root or os.getcwd()
    if "intersphinx_mapping" in globals():
        core_sisters: list[tuple[str, str, bool]] = [
            ("euclid", "euclid", org == "geometor"),
            ("elements", "elements", org == "geometor"),
            ("catalog", "catalog", False),
            ("geometor", "geometor.com", False),
        ]
        if org == "photon-platform":
            core_sisters.extend(
                [
                    ("publish", "publish", False),
                    ("clerk", "clerk", False),
                    ("photon", "photon-platform.github.io", False),
                ]
            )
        for alias, sister_repo, always_remote in core_sisters:
            if repo == sister_repo:
                intersphinx_mapping.pop(alias, None)
                continue
            local_inv = os.path.abspath(
                os.path.join(base_root, "..", sister_repo, "docs", "objects.inv")
            )
            base_url = _sister_base_url(org if alias in ("publish", "clerk", "photon") else "geometor", sister_repo)
            if os.path.isfile(local_inv):
                intersphinx_mapping[alias] = (base_url, (local_inv, None))
            elif always_remote:
                intersphinx_mapping[alias] = (base_url, None)

    # Add exclusion for the main package index to avoid duplicates with modules/index.rst
    # We assume the structure modules/api/<namespace>/<repo>/index.rst
    # We use the 'include' variable parsed from pyproject.toml
    if 'include' in globals() and include and include != '*':
        # Construct path: modules/api/<include>/<repo>/index.rst
        # e.g. modules/api/photon_platform/publish/index.rst
        exclusion = f"modules/api/{include}/{repo}/index.rst"
        if 'exclude_patterns' in globals() and exclusion not in exclude_patterns:
            exclude_patterns.append(exclusion)
    html_context.update(
        {
            "display_github": True,
            "github_user": org,
            "github_repo": repo,
            "github_url": f"https://github.com/{org}/{repo}",
            "support_url": f"https://github.com/{org}/{repo}/issues",
            "github_version": "main",
            "conf_py_path": "/docsrc/",
            "org_name": org_name,
            "repo_name": repo_name,
        }
    )


year = datetime.now().year


os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib-publish")

# -- Sphinx Options -----------------------------------------------------------

# Walk up from the current working directory to find pyproject.toml first
# so we can also inspect docsrc/ for optional non-parallel-safe extensions.
current_dir = os.getcwd()
project_root = None
pyproject_path = None
include = None  # Initialize include

while current_dir != os.path.dirname(current_dir):
    potential_path = os.path.join(current_dir, 'pyproject.toml')
    if os.path.exists(potential_path):
        project_root = current_dir
        pyproject_path = potential_path
        break
    current_dir = os.path.dirname(current_dir)


def _docsrc_uses_directives(root_dir: str | None, markers: tuple[str, ...]) -> dict[str, bool]:
    found = {m: False for m in markers}
    if not root_dir:
        return found
    dsrc = os.path.join(root_dir, "docsrc")
    if not os.path.isdir(dsrc):
        return found
    for r, dirs, files in os.walk(dsrc):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("_static", "_templates", "centers")]
        for fn in files:
            if fn.endswith(".rst"):
                try:
                    with open(os.path.join(r, fn), encoding="utf-8", errors="ignore") as fh:
                        txt = fh.read()
                    for m in markers:
                        if not found[m] and m in txt:
                            found[m] = True
                    if all(found.values()):
                        return found
                except OSError:
                    pass
    return found


_opt_directives = _docsrc_uses_directives(project_root, (".. revealjs", ".. carousel"))

extensions = [
    "sphinx.ext.intersphinx",
    "sphinx.ext.githubpages",
    "sphinx.ext.graphviz",
    "sphinx.ext.mathjax",
    "sphinx.ext.todo",
    "sphinx.ext.napoleon",
    "sphinxcontrib.youtube",
    "myst_parser",
    "sphinxcontrib.jquery",
    "photon_platform.publish.cards",
    "photon_platform.publish.directives.card",
    "photon_platform.publish.directives.collection",
    "photon_platform.publish.directives.elements",
    "photon_platform.publish.roles.geometry",
    "photon_platform.publish.bibliography",
    "photon_platform.publish.book",
    "photon_platform.publish.images",
    "autoapi.extension",
]

if _opt_directives[".. revealjs"]:
    extensions.extend(["sphinx_revealjs", "sphinx_revealjs.ext.footnotes"])
if _opt_directives[".. carousel"]:
    extensions.append("sphinx_carousel.carousel")

ogp_social_cards = {"enable": False}
graphviz_output_format = "svg"
intersphinx_timeout = 3

mathjax4_config = {
    "options": {
        "ignoreHtmlClass": ".*|etc-lazy-math",
        "processHtmlClass": "math|arithmatex",
        "enableComplexity": True,
        "makeCollapsible": True,
        "menuOptions": {
            "settings": {
                "zoom": "Click",
                "zscale": "200%",
                "collapsible": True,
                "enrich": True,
                "speech": False,
                "braille": False,
                "assistiveMml": False,
            }
        },
    },
    "output": {
        "displayOverflow": "linebreak",
        "linebreaks": {
            "inline": True,
        },
    },
}

# Default fallback
autoapi_dirs = [os.path.abspath('../src')]

if project_root and pyproject_path:
    try:
        with open(pyproject_path, 'rb') as f:
            pyproject_data = tomllib.load(f)
        
        # Extract package configuration
        find_config = pyproject_data.get('tool', {}).get('setuptools', {}).get('packages', {}).get('find', {})
        default_where = ['src'] if os.path.isdir(os.path.join(project_root, 'src')) else ['.']
        where = find_config.get('where', default_where)[0]
        include = find_config.get('include', ['*'])[0]
        if include == '*':
            flit_name = pyproject_data.get('tool', {}).get('flit', {}).get('module', {}).get('name')
            if flit_name:
                include = flit_name.split('.')[0]
        
        src_path = os.path.join(project_root, where)
        if include == '*' and os.path.isdir(src_path):
            subdirs = [
                d for d in os.listdir(src_path)
                if os.path.isdir(os.path.join(src_path, d))
                and not d.startswith('.')
                and not d.endswith('.egg-info')
                and d != '__pycache__'
            ]
            if len(subdirs) == 1:
                include = subdirs[0]
        
        # Add src to sys.path so that modules can be imported
        if src_path not in sys.path:
            sys.path.insert(0, src_path)
            
        # Determine autoapi_dirs
        # If include is a specific package (not wildcard), point to it for namespace support
        # This mimics the 'geometor' configuration: ../src/geometor
        if include and '*' not in include:
            autoapi_dirs = [os.path.join(src_path, include)]
        else:
            autoapi_dirs = [src_path]
            
    except (OSError, tomllib.TOMLDecodeError, KeyError, IndexError) as e:
        print(f"Warning: Error parsing pyproject.toml for AutoAPI config: {e}")

if not any(os.path.isdir(d) for d in autoapi_dirs) and "autoapi.extension" in extensions:
    extensions.remove("autoapi.extension")

autoapi_ignore = [
    '*migrations*',
    '*venv*',
    '*.venv*',
    '*tests*',
    '*/conf.py',
    '*scripts*',
]

autoapi_options = [
    'members',
    'undoc-members',
    'show-inheritance',
    'show-module-summary',
    'special-members',
    'imported-members',
    # 'inherited-members',
]
autoapi_root = 'modules/api'
autoapi_python_use_implicit_namespaces = True
autoapi_keep_files = True

# Add any paths that contain templates here, relative to this directory.
templates_path = ["_templates"]

# The suffix(es) of source filenames.
source_suffix = {
    ".rst": "restructuredtext",
    ".txt": "markdown",
    ".md": "markdown",
}

# The master toctree document.
master_doc = "index"

# The language for content autogenerated by Sphinx. Refer to documentation
# for a list of supported languages.
language = "en"

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
exclude_patterns = [".archive", ".docs", "tests", "*.egg-info"]

# The name of the Pygments (syntax highlighting) style to use.
pygments_style = "gruvbox-dark"

# If true, `todo` and `todoList` produce output, else they produce nothing.
todo_include_todos = True


# -- Options for HTML output ----------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.


html_theme = "foundation"


# Add any paths that contain custom themes here, relative to this directory.
html_theme_path = [os.path.abspath(os.path.join(os.path.dirname(__file__), 'themes'))]

# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builtin static files,
# so a file named "default.css" will overwrite the builtin "default.css".
html_static_path = ["_static"]

# Output file base name for HTML help builder.
htmlhelp_basename = "help_doc"


html_theme_options = {
    "display_version": False,
    "navigation_depth": -1,
    "prev_next_buttons_location": "both",
    "collapse_navigation": False,
    "includehidden": True,
    "titles_only": False,
    "sticky_navigation": True,
}

intersphinx_mapping = {
    "python": ("https://docs.python.org/3.13", None),
    "sympy": ("https://docs.sympy.org/latest", None),
}

html_logo = "_static/logo.png"
html_favicon = "_static/favicon.ico"

autodoc_default_options = {
    "members": True,
    "member-order": "bysource",
    #  'special-members': '__init__',
    "undoc-members": True,
    #  'exclude-members': '__weakref__'
    "show-inheritance": True,
}

html_permalinks = True

# Fixed RST underline-character to heading-level (h1..h6) mapping across all pages
rst_fixed_section_levels = {
    "=": 1,
    "-": 2,
    "~": 3,
    "^": 4,
    '"': 5,
    "'": 6,
}
