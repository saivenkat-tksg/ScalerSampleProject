output "cluster_name" {
  value = module.eks.cluster_name
}

output "region" {
  value = var.region
}

output "rds_endpoint" {
  value = aws_db_instance.main.address
}

output "db_username" {
  value = aws_db_instance.main.username
}

output "db_password" {
  value     = random_password.db.result
  sensitive = true
}