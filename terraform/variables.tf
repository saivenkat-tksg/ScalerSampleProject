variable "region" {
  type    = string
  default = "ap-south-1"
}

variable "cluster_name" {
  type    = string
  default = "task-board-eks"
}

variable "kubernetes_version" {
  type    = string
  default = "1.36"
}

variable "my_ip_cidr" {
  type        = string
  description = "Your public IP in CIDR form, allowed to reach the EKS API"
}


variable "node_instance_type" {
  type    = string
  default = "c7i-flex.large"
}

variable "db_instance_class" {
  type    = string
  default = "db.t3.micro"
}