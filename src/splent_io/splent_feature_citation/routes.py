from flask import render_template
from splent_io.splent_feature_citation import citation_bp


@citation_bp.route("/citation", methods=["GET"])
def index():
    return render_template("citation/index.html")
