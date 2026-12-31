data "aws_availability_zones" "available" {
  state = "available"
}

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 6.0"

  name = "task-board-vpc"
  cidr = "10.0.0.0/16"
  azs  = slice(data.aws_availability_zones.available.names, 0, 2)

  public_subnets   = ["10.0.0.0/24"]
  private_subnets  = ["10.0.1.0/24", "10.0.2.0/24"]
  database_subnets = ["10.0.21.0/24", "10.0.22.0/24"]

  # One NAT gateway for outbound access from the worker nodes
  enable_nat_gateway = true
  single_nat_gateway = true

  # Separate route table, so the database has no internet route
  create_database_subnet_group       = true
  create_database_subnet_route_table = true

  enable_dns_hostnames = true
}