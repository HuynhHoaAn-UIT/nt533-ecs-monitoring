param(
    [string]$AwsProfile = 'default',
    [string]$Region = 'us-east-1',
    [string]$ImageOwner = 'HuynhHoaAn-UIT',
    [string]$ExecutionRoleName = 'ecsTaskExecutionRole'
)
$ErrorActionPreference = 'Stop'
$env:AWS_PAGER = ''

function Aws-Check { if ($LASTEXITCODE -ne 0) { throw 'AWS CLI command failed. Read the error above.' } }
$account = (& aws.exe sts get-caller-identity --profile $AwsProfile --region $Region --query Account --output text).Trim()
Aws-Check
Write-Host "Account: $account" -ForegroundColor Cyan
$role = (& aws.exe iam get-role --role-name $ExecutionRoleName --profile $AwsProfile --query 'Role.Arn' --output text).Trim()
Aws-Check

foreach($svc in @('auth','product','order','payment')) {
    # GHCR package must be public, otherwise ECS needs registry credentials in Secrets Manager.
    $image = "ghcr.io/$($ImageOwner.ToLower())/nt533-$svc`:latest"
    $definition = @{
        family = "nt533-$svc"
        networkMode = 'bridge'
        requiresCompatibilities = @('EC2')
        cpu = '128'
        memory = '256'
        executionRoleArn = $role
        containerDefinitions = @(@{
            name = $svc
            image = $image
            essential = $true
            cpu = 128
            memoryReservation = 128
            portMappings = @(@{containerPort=8080;hostPort=0;protocol='tcp'})
            environment = @(@{name='SERVICE_NAME';value=$svc},@{name='PORT';value='8080'})
            logConfiguration = @{
                logDriver = 'awslogs'
                options = @{'awslogs-group'='/ecs/nt533-mock';'awslogs-region'=$Region;'awslogs-stream-prefix'=$svc}
            }
        })
    }
    $file = Join-Path $env:TEMP "nt533-$svc-task.json"
    $definition | ConvertTo-Json -Depth 15 | Set-Content -Path $file -Encoding ascii
    & aws.exe ecs register-task-definition --cli-input-json "file://$file" --profile $AwsProfile --region $Region --query 'taskDefinition.taskDefinitionArn' --output text
    Aws-Check
    Write-Host "Registered task definition nt533-$svc with $image" -ForegroundColor Green
}
