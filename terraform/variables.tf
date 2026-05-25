variable "project_name" {
  description = "Prefix used for naming Docker resources."
  type        = string
  default     = "pathforge"
}

variable "web_image" {
  description = "Docker image for the Flask web app (e.g. yourdockerhub/pathforge:latest)."
  type        = string
  default     = "pathforge:local"
}

variable "build_local_image" {
  description = "If true, build the Flask image from the parent directory instead of pulling."
  type        = bool
  default     = true
}

variable "postgres_image" {
  description = "Postgres image tag."
  type        = string
  default     = "postgres:16-alpine"
}

variable "web_port" {
  description = "Host port to expose Flask on."
  type        = number
  default     = 4567
}

variable "db_port" {
  description = "Host port to expose Postgres on (for local debugging)."
  type        = number
  default     = 5432
}

variable "postgres_user" {
  description = "Postgres username."
  type        = string
  default     = "pathforge"
}

variable "postgres_password" {
  description = "Postgres password."
  type        = string
  sensitive   = true
  default     = "pathforge"
}

variable "postgres_db" {
  description = "Postgres database name."
  type        = string
  default     = "pathforge"
}

variable "database_url" {
  description = <<EOT
    Full SQLAlchemy database URL. Defaults to the in-network DSN built from the
    Postgres variables above (host = `db`, the container name on the
    pathforge network). Override only if you need to point Flask elsewhere.
  EOT
  type        = string
  default     = ""
}

variable "secret_key" {
  description = "Flask SECRET_KEY."
  type        = string
  sensitive   = true
  default     = "change-me-in-tfvars"
}

variable "jwt_secret_key" {
  description = "JWT signing secret."
  type        = string
  sensitive   = true
  default     = "change-me-in-tfvars"
}

variable "jwt_expiration_hours" {
  description = "JWT lifetime in hours."
  type        = number
  default     = 24
}

variable "groq_api_key" {
  description = "Groq API key."
  type        = string
  sensitive   = true
}

variable "groq_model" {
  description = "Groq model name."
  type        = string
  default     = "llama-3.3-70b-versatile"
}
