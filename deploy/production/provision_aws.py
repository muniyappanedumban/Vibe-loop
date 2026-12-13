"""Provision VibeLoop PRODUCTION, Option A (owner-approved 27 Nov 2026), in ap-south-1. Idempotent: re-running finds
resources by the tag Project=vibeloop + Name and creates only what is missing. Never touches untagged resources (the owner's other projects).

  EC2 t3.large (Ubuntu 24.04, 60 GB gp3, Elastic IP, instance role)  ->  Docker Compose stack in deploy/production
  RDS PostgreSQL 16 db.t4g.medium, single-AZ, 50 GB gp3 encrypted, 7-day automated backups, not public
  S3 vibeloop-prod-media-<acct> (private) + CloudFront (Origin Access Control)  ->  MEDIA_PUBLIC_BASE
  S3 vibeloop-prod-backups-<acct> (private, 35-day lifecycle)                   ->  nightly pg_dump (backup-s3.sh)
  Secrets Manager vibeloop/prod/app (generated app secrets + DB password)      ->  copied to the host .env at deploy
  SNS vibeloop-prod-alerts -> email (owner confirms the subscription mail) + CloudWatch alarms

Run with credentials for account 012457436392 (AWS MCP run_script, or locally: python provision_aws.py).
Prints the Elastic IP for the DNS records: api / admin / root of vibeloop.dendoadd.in and of loopvib.dendoadd.in.
"""
import json, secrets, string, time
import boto3

REGION, ACCOUNT = "ap-south-1", "012457436392"
TAGS = [{"Key": "Project", "Value": "vibeloop"}, {"Key": "Env", "Value": "production"}]
ALERT_EMAIL = "support@dendo.store"
NAME = "vibeloop-prod"


def tag(name): return TAGS + [{"Key": "Name", "Value": name}]
def pw(n=40): return "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(n))


def main():
    s = boto3.Session(region_name=REGION)
    assert s.client("sts").get_caller_identity()["Account"] == ACCOUNT, "wrong AWS account"
    ec2, rds, s3, cf = s.client("ec2"), s.client("rds"), s.client("s3"), s.client("cloudfront")
    iam, sm, sns, cw = s.client("iam"), s.client("secretsmanager"), s.client("sns"), s.client("cloudwatch")
    out = {}

    # ---- network: default VPC, two security groups (host, database)
    vpc = ec2.describe_vpcs(Filters=[{"Name": "isDefault", "Values": ["true"]}])["Vpcs"][0]["VpcId"]
    def sg(name, desc):
        f = ec2.describe_security_groups(Filters=[{"Name": "group-name", "Values": [name]}, {"Name": "vpc-id", "Values": [vpc]}])["SecurityGroups"]
        if f: return f[0]["GroupId"]
        g = ec2.create_security_group(GroupName=name, Description=desc, VpcId=vpc,
                                      TagSpecifications=[{"ResourceType": "security-group", "Tags": tag(name)}])["GroupId"]
        return g
    host_sg = sg(f"{NAME}-host", "VibeLoop prod host: web, TURN")
    db_sg = sg(f"{NAME}-db", "VibeLoop prod RDS: only from the host")
    def allow(g, perms):
        try: ec2.authorize_security_group_ingress(GroupId=g, IpPermissions=perms)
        except ec2.exceptions.ClientError as e:
            if "InvalidPermission.Duplicate" not in str(e): raise
    world = [{"CidrIp": "0.0.0.0/0"}]
    allow(host_sg, [{"IpProtocol": "tcp", "FromPort": p, "ToPort": p, "IpRanges": world} for p in (80, 443, 3478)]
          + [{"IpProtocol": "udp", "FromPort": 3478, "ToPort": 3478, "IpRanges": world},
             {"IpProtocol": "udp", "FromPort": 49160, "ToPort": 49999, "IpRanges": world}])
    allow(db_sg, [{"IpProtocol": "tcp", "FromPort": 5432, "ToPort": 5432, "UserIdGroupPairs": [{"GroupId": host_sg}]}])

    # ---- S3 buckets
    media_b, backup_b = f"{NAME}-media-{ACCOUNT}", f"{NAME}-backups-{ACCOUNT}"
    for b in (media_b, backup_b):
        try: s3.create_bucket(Bucket=b, CreateBucketConfiguration={"LocationConstraint": REGION})
        except s3.exceptions.BucketAlreadyOwnedByYou: pass
        s3.put_public_access_block(Bucket=b, PublicAccessBlockConfiguration={k: True for k in ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")})
        s3.put_bucket_encryption(Bucket=b, ServerSideEncryptionConfiguration={"Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]})
        s3.put_bucket_tagging(Bucket=b, Tagging={"TagSet": tag(b)})
    s3.put_bucket_versioning(Bucket=backup_b, VersioningConfiguration={"Status": "Enabled"})
    s3.put_bucket_lifecycle_configuration(Bucket=backup_b, LifecycleConfiguration={"Rules": [
        {"ID": "keep-35-days", "Status": "Enabled", "Filter": {"Prefix": "db/"}, "Expiration": {"Days": 35}, "NoncurrentVersionExpiration": {"NoncurrentDays": 7}}]})

    # ---- CloudFront for media (Origin Access Control: bucket stays private)
    dists = [d for d in cf.list_distributions().get("DistributionList", {}).get("Items", []) if d.get("Comment") == f"{NAME}-media"]
    if dists: dist = dists[0]
    else:
        oac = cf.create_origin_access_control(OriginAccessControlConfig={"Name": f"{NAME}-media-oac", "SigningProtocol": "sigv4",
                                              "SigningBehavior": "always", "OriginAccessControlOriginType": "s3"})["OriginAccessControl"]["Id"]
        dist = cf.create_distribution_with_tags(DistributionConfigWithTags={"Tags": {"Items": tag(f"{NAME}-media")}, "DistributionConfig": {
            "CallerReference": f"{NAME}-media", "Comment": f"{NAME}-media", "Enabled": True, "PriceClass": "PriceClass_200",
            "Origins": {"Quantity": 1, "Items": [{"Id": "media", "DomainName": f"{media_b}.s3.{REGION}.amazonaws.com", "OriginAccessControlId": oac,
                                                  "S3OriginConfig": {"OriginAccessIdentity": ""}}]},
            "DefaultCacheBehavior": {"TargetOriginId": "media", "ViewerProtocolPolicy": "redirect-to-https", "Compress": True,
                                     "CachePolicyId": "658327ea-f89d-4fab-a63d-7e88639e58f6"}}})["Distribution"]   # managed CachingOptimized
        s3.put_bucket_policy(Bucket=media_b, Policy=json.dumps({"Version": "2012-10-17", "Statement": [{
            "Sid": "CloudFrontRead", "Effect": "Allow", "Principal": {"Service": "cloudfront.amazonaws.com"}, "Action": "s3:GetObject",
            "Resource": f"arn:aws:s3:::{media_b}/public/*", "Condition": {"StringEquals": {"AWS:SourceArn": dist["ARN"]}}}]}))
    out["media_public_base"] = f"https://{dist['DomainName']}/public"

    # ---- secrets (generated once; never printed)
    sec_name = "vibeloop/prod/app"
    try: sec = json.loads(sm.get_secret_value(SecretId=sec_name)["SecretString"])
    except sm.exceptions.ResourceNotFoundException:
        sec = {k: pw() for k in ("JWT_SECRET", "APPROVAL_SECRET", "OTP_SECRET", "MASTER_KEY", "AI_HASH_KEY", "PII_INDEX_KEY", "MEDIA_LINK_KEY", "HMAC_ROOT_KEY", "TURN_SECRET", "METRICS_TOKEN", "DB_PASSWORD")}
        sm.create_secret(Name=sec_name, SecretString=json.dumps(sec), Tags=tag(sec_name))

    # ---- RDS
    db_id = f"{NAME}-db"
    try: db = rds.describe_db_instances(DBInstanceIdentifier=db_id)["DBInstances"][0]
    except rds.exceptions.DBInstanceNotFoundFault:
        db = rds.create_db_instance(DBInstanceIdentifier=db_id, Engine="postgres", EngineVersion="16", DBInstanceClass="db.t4g.medium",
                                    AllocatedStorage=50, StorageType="gp3", StorageEncrypted=True, MultiAZ=False, PubliclyAccessible=False,
                                    DBName="vibeloop", MasterUsername="vibeloop", MasterUserPassword=sec["DB_PASSWORD"],
                                    VpcSecurityGroupIds=[db_sg], BackupRetentionPeriod=7, PreferredBackupWindow="20:30-21:00",   # 02:00 IST
                                    PreferredMaintenanceWindow="sun:21:30-sun:22:00", DeletionProtection=True, CopyTagsToSnapshot=True,
                                    AutoMinorVersionUpgrade=True, Tags=tag(db_id),
                                    EnableCloudwatchLogsExports=["postgresql", "upgrade"])["DBInstance"]   # CERT-In (iv): DB logs to CloudWatch. Keep the RDS defaults log_statement=none, log_min_duration_statement=-1: no query text or personal data in logs

    # ---- IAM role for the host: media bucket rw, backups write, read its secret, CloudWatch agent
    role = f"{NAME}-host"
    try: iam.get_role(RoleName=role)
    except iam.exceptions.NoSuchEntityException:
        iam.create_role(RoleName=role, Tags=tag(role), AssumeRolePolicyDocument=json.dumps({"Version": "2012-10-17", "Statement": [
            {"Effect": "Allow", "Principal": {"Service": "ec2.amazonaws.com"}, "Action": "sts:AssumeRole"}]}))
        iam.create_instance_profile(InstanceProfileName=role); iam.add_role_to_instance_profile(InstanceProfileName=role, RoleName=role)
        time.sleep(10)
    iam.put_role_policy(RoleName=role, PolicyName="vibeloop-prod-host", PolicyDocument=json.dumps({"Version": "2012-10-17", "Statement": [
        {"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"], "Resource": f"arn:aws:s3:::{media_b}/*"},
        {"Effect": "Allow", "Action": ["s3:ListBucket"], "Resource": [f"arn:aws:s3:::{media_b}", f"arn:aws:s3:::{backup_b}"]},
        {"Effect": "Allow", "Action": ["s3:PutObject", "s3:GetObject"], "Resource": f"arn:aws:s3:::{backup_b}/*"},
        {"Effect": "Allow", "Action": ["secretsmanager:GetSecretValue"], "Resource": f"arn:aws:secretsmanager:{REGION}:{ACCOUNT}:secret:{sec_name}*"},
        {"Effect": "Allow", "Action": ["cloudwatch:PutMetricData", "logs:CreateLogStream", "logs:PutLogEvents", "logs:CreateLogGroup"], "Resource": "*"}]}))

    # ---- app logs: CloudWatch Logs in ap-south-1 (India), kept 180 days (CERT-In Directions 28 Apr 2022 (iv))
    logs = s.client("logs")
    if not logs.describe_log_groups(logGroupNamePrefix=f"{NAME}-app")["logGroups"]:
        logs.create_log_group(logGroupName=f"{NAME}-app", tags={t["Key"]: t["Value"] for t in tag(f"{NAME}-app")})
    logs.put_retention_policy(logGroupName=f"{NAME}-app", retentionInDays=180)
    for g in (f"/aws/rds/instance/{NAME}-db/postgresql", f"/aws/rds/instance/{NAME}-db/upgrade", f"{NAME}-host"):   # DB + host logs, 180 days
        if not logs.describe_log_groups(logGroupNamePrefix=g)["logGroups"]: logs.create_log_group(logGroupName=g)
        logs.put_retention_policy(logGroupName=g, retentionInDays=180)

    # ---- EC2 host
    found = ec2.describe_instances(Filters=[{"Name": "tag:Name", "Values": [f"{NAME}-host"]}, {"Name": "tag:Project", "Values": ["vibeloop"]},
                                            {"Name": "instance-state-name", "Values": ["pending", "running", "stopped"]}])["Reservations"]
    if found: inst = found[0]["Instances"][0]["InstanceId"]
    else:
        ami = s.client("ssm").get_parameter(Name="/aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id")["Parameter"]["Value"]
        user_data = ("#!/bin/bash\nset -e\napt-get update -y\napt-get install -y docker.io docker-compose-v2 git awscli chrony\nusermod -aG docker ubuntu\n"
                     # CERT-In Directions 28 Apr 2022 (i): sync clocks with NIC / NPL NTP; Amazon Time Sync only as the last fallback
                     "printf 'server samay1.nic.in iburst prefer\\nserver samay2.nic.in iburst\\nserver time.nplindia.org iburst\\nserver 169.254.169.123 iburst\\n' > /etc/chrony/sources.d/india.sources\n"
                     "sed -i 's/^pool /#pool /' /etc/chrony/chrony.conf\nsystemctl restart chrony\n"
                     # CERT-In (iv): host auth + system logs to CloudWatch group vibeloop-prod-host (ap-south-1, 180 days) via journald -> docker awslogs relay
                     "printf 'FROM debian:stable-slim\\nRUN apt-get update -qq && apt-get install -y -qq --no-install-recommends systemd && rm -rf /var/lib/apt/lists/*\\n' | docker build -q -t vibeloop/host-logs:1 -\n"
                     # built once at provisioning; restarts reuse the local image (no package download on restart)
                     "docker run -d --name host-logs --restart unless-stopped -v /var/log/journal:/var/log/journal:ro -v /run/log/journal:/run/log/journal:ro --log-driver awslogs --log-opt awslogs-region=ap-south-1 --log-opt awslogs-group=vibeloop-prod-host vibeloop/host-logs:1 journalctl -f -D /var/log/journal -o short-iso\n")
        inst = ec2.run_instances(ImageId=ami, InstanceType="t3.large", MinCount=1, MaxCount=1, SecurityGroupIds=[host_sg],
                                 IamInstanceProfile={"Name": role}, UserData=user_data, MetadataOptions={"HttpTokens": "required"},
                                 BlockDeviceMappings=[{"DeviceName": "/dev/sda1", "Ebs": {"VolumeSize": 60, "VolumeType": "gp3", "Encrypted": True}}],
                                 TagSpecifications=[{"ResourceType": t, "Tags": tag(f"{NAME}-host")} for t in ("instance", "volume")])["Instances"][0]["InstanceId"]
        ec2.get_waiter("instance_running").wait(InstanceIds=[inst])
    eips = ec2.describe_addresses(Filters=[{"Name": "tag:Name", "Values": [f"{NAME}-eip"]}])["Addresses"]
    if eips: ip = eips[0]["PublicIp"]
    else:
        a = ec2.allocate_address(Domain="vpc", TagSpecifications=[{"ResourceType": "elastic-ip", "Tags": tag(f"{NAME}-eip")}])
        ec2.associate_address(AllocationId=a["AllocationId"], InstanceId=inst); ip = a["PublicIp"]
    out.update(instance=inst, elastic_ip=ip)

    # ---- alerts
    topic = sns.create_topic(Name=f"{NAME}-alerts", Tags=tag(f"{NAME}-alerts"))["TopicArn"]
    subs = sns.list_subscriptions_by_topic(TopicArn=topic)["Subscriptions"]
    if not any(x["Endpoint"] == ALERT_EMAIL for x in subs): sns.subscribe(TopicArn=topic, Protocol="email", Endpoint=ALERT_EMAIL)
    def alarm(name, ns, metric, dims, op, thr, stat="Average", periods=3):
        cw.put_metric_alarm(AlarmName=f"{NAME}-{name}", Namespace=ns, MetricName=metric, Dimensions=dims, Statistic=stat, Period=300,
                            EvaluationPeriods=periods, Threshold=thr, ComparisonOperator=op, AlarmActions=[topic], OKActions=[topic],
                            TreatMissingData="breaching" if metric == "StatusCheckFailed" else "notBreaching", Tags=tag(f"{NAME}-{name}"))
    i = [{"Name": "InstanceId", "Value": inst}]; d = [{"Name": "DBInstanceIdentifier", "Value": db_id}]
    alarm("host-status", "AWS/EC2", "StatusCheckFailed", i, "GreaterThanOrEqualToThreshold", 1, "Maximum", 2)
    alarm("host-cpu", "AWS/EC2", "CPUUtilization", i, "GreaterThanThreshold", 80)
    alarm("db-cpu", "AWS/RDS", "CPUUtilization", d, "GreaterThanThreshold", 80)
    alarm("db-storage", "AWS/RDS", "FreeStorageSpace", d, "LessThanThreshold", 5 * 1024 ** 3, "Minimum", 1)
    alarm("db-connections", "AWS/RDS", "DatabaseConnections", d, "GreaterThanThreshold", 300, "Maximum", 2)

    db = rds.describe_db_instances(DBInstanceIdentifier=db_id)["DBInstances"][0]
    out.update(db_status=db["DBInstanceStatus"], db_host=(db.get("Endpoint") or {}).get("Address"), media_bucket=media_b, backup_bucket=backup_b,
               secret=sec_name, alerts_topic=topic, dns={"api.vibeloop.dendoadd.in": ip, "admin.vibeloop.dendoadd.in": ip, "vibeloop.dendoadd.in": ip,
                    "api.loopvib.dendoadd.in": ip, "admin.loopvib.dendoadd.in": ip, "loopvib.dendoadd.in": ip})
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main()
