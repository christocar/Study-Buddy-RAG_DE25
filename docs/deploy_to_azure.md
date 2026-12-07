# Deploy to Azure

Our app runs in Azure here: **https://app-study-buddy-cc.azurewebsites.net**

## How it works

- **The frontend** (the pages you click) runs as a website in Azure.
- **The backend** (FastAPI) runs in its own container. LanceDB lives inside it.
- **Postgres** runs as its own database in Azure.
- When we **merge to `main`**, GitHub puts the new code in Azure by itself.

You don't need Azure access to use the app. Just open the link.

## 3 things to know

**1. After a new deploy, empty the database.**
A deploy restarts the backend, and that wipes LanceDB (the vectors). Postgres keeps its rows. So the app thinks your files are still there, but can't find anything in them. Empty Postgres, then upload your files again (see "Empty the database" below).

**2. YouTube doesn't work in Azure.**
YouTube blocks requests from cloud servers. Instead: on YouTube, click **Show transcript**, copy the text, save it as a `.txt` file and upload that.

**3. Delete it after the demo.**
Azure charges by the hour. Christoffer runs `terraform destroy` when we're done.

---

## For Christoffer: setup and commands

### Build it (once)

Docker must be running, and `az login` done.

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # fill in the keys, never commit it
terraform init
terraform apply
```

### Empty the database (after every deploy)

**In our deploy, only Christoffer can do this:** it's his Azure account, Reader access isn't enough to add a firewall rule, and the password is only in his `terraform.tfvars`. So after a deploy, Christoffer resets the database. The commands are here so anyone can reset their own deploy.

The database only lets Azure in. So you let your own computer in for a minute, run one command, and lock it again. Run this **from the repo root**:

```bash
RG=rg-study-buddy
PG=psql-study-buddy-dk-cc
MYIP=$(curl -s https://api.ipify.org)

# 1. let your computer in
az postgres flexible-server firewall-rule create -g $RG --server-name $PG \
  --name my-ip --start-ip-address $MYIP --end-ip-address $MYIP -o none

# 2. empty the tables (password is read hidden, not stored in history)
read -s -p "Postgres password: " PGPASSWORD; echo; export PGPASSWORD
docker run --rm -i -e PGPASSWORD postgres:17 psql \
  "host=$PG.postgres.database.azure.com dbname=study_buddy user=study_buddy sslmode=require" \
  -c "TRUNCATE chunks, documents RESTART IDENTITY;"

# 3. lock it again, and forget the password
az postgres flexible-server firewall-rule delete -g $RG --server-name $PG --name my-ip --yes
unset PGPASSWORD
```

### Create the tables (once)

The new database starts empty, with no tables. Do the same three steps, but in step 2 use `< sql/schema.sql` instead of `-c "TRUNCATE ..."`.

### Turn on automatic deploys (once)

In GitHub: **Settings → Secrets and variables → Actions**. Add the 3 Azure login secrets, and these variables from `terraform output`:

- `ACR_LOGIN_SERVER` = `login_server`
- `RESOURCE_GROUP` = `resource_group`
- `BACKEND_APP` = `backend_app`
- `FRONTEND_APP` = `frontend_app`
- `DEPLOY_ENABLED` = `true`

### Delete everything

```bash
cd terraform
terraform destroy
```
