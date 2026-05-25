locals {
  database_url = var.database_url != "" ? var.database_url : format(
    "postgresql://%s:%s@db:5432/%s",
    var.postgres_user,
    var.postgres_password,
    var.postgres_db,
  )
}

# ---------------------------------------------------------------------------
# Network + persistent volume
# ---------------------------------------------------------------------------
resource "docker_network" "pathforge" {
  name   = "${var.project_name}-net"
  driver = "bridge"
}

resource "docker_volume" "pgdata" {
  name = "${var.project_name}-pgdata"
}

# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------
resource "docker_image" "postgres" {
  name         = var.postgres_image
  keep_locally = true
}

# Build the Flask image locally from the project root, OR pull a published
# image (e.g. from Docker Hub), controlled by `build_local_image`.
resource "docker_image" "web" {
  name         = var.web_image
  keep_locally = true

  dynamic "build" {
    for_each = var.build_local_image ? [1] : []
    content {
      context    = "${path.module}/.."
      dockerfile = "Dockerfile"
      tag        = [var.web_image]
    }
  }
}

# ---------------------------------------------------------------------------
# Postgres container
# ---------------------------------------------------------------------------
resource "docker_container" "db" {
  name  = "${var.project_name}-db"
  image = docker_image.postgres.image_id

  env = [
    "POSTGRES_USER=${var.postgres_user}",
    "POSTGRES_PASSWORD=${var.postgres_password}",
    "POSTGRES_DB=${var.postgres_db}",
  ]

  networks_advanced {
    name    = docker_network.pathforge.name
    aliases = ["db"]
  }

  ports {
    internal = 5432
    external = var.db_port
  }

  volumes {
    volume_name    = docker_volume.pgdata.name
    container_path = "/var/lib/postgresql/data"
  }

  healthcheck {
    test = [
      "CMD-SHELL",
      "pg_isready -U ${var.postgres_user} -d ${var.postgres_db}",
    ]
    interval     = "5s"
    timeout      = "5s"
    retries      = 10
    start_period = "5s"
  }

  restart = "unless-stopped"
}

# ---------------------------------------------------------------------------
# Flask web container
# ---------------------------------------------------------------------------
resource "docker_container" "web" {
  name  = "${var.project_name}-web"
  image = docker_image.web.image_id

  depends_on = [docker_container.db]

  env = [
    "DATABASE_URL=${local.database_url}",
    "SECRET_KEY=${var.secret_key}",
    "JWT_SECRET_KEY=${var.jwt_secret_key}",
    "JWT_EXPIRATION_HOURS=${var.jwt_expiration_hours}",
    "GROQ_API_KEY=${var.groq_api_key}",
    "GROQ_MODEL=${var.groq_model}",
    "AUTO_CREATE_TABLES=1",
  ]

  networks_advanced {
    name = docker_network.pathforge.name
  }

  ports {
    internal = 4567
    external = var.web_port
  }

  restart = "unless-stopped"
}
