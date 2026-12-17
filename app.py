from flask import Flask

from config import Config
from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.customer import customer_bp
from routes.main import main_bp
from routes.tailor import tailor_bp
from scripts.seed_data import seed_if_empty
from services.auth import get_current_user


def create_app(auto_seed: bool = True) -> Flask:
    """Application factory for TailorBooking."""
    app = Flask(__name__)
    app.config.from_object(Config)

    # Register modular blueprints
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(tailor_bp)
    app.register_blueprint(admin_bp)

    # Inject current user & mode into all Jinja2 templates
    @app.context_processor
    def inject_globals():
        return {
            "current_user": get_current_user(),
            "storage_mode": Config.STORAGE_MODE.upper(),
        }

    if auto_seed and Config.STORAGE_MODE == "local":
        seed_if_empty()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.DEBUG)
