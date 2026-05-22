# E2E Networks LINSTOR Addon Driver

## Overview

This repository contains the E2E Networks fork of the LINBIT LINSTOR addon for OpenNebula. This codebase is based on the upstream [LINBIT addon-linstor](https://github.com/LINBIT/addon-linstor) project, specifically cloned from [release v3.0.4](https://github.com/LINBIT/addon-linstor/releases/tag/v3.0.4).

## Compatibility

⚠️ **Important**: This repository does **not** support OpenNebula 6.4.5 as it has not been tested. This addon is tested on OpenNebula 6.10.1.

## Repository Structure

- `datastore/linstor/` - Datastore driver scripts for LINSTOR storage
- `tm/linstor/` - Transfer Manager scripts for LINSTOR operations

## Contributing

This is an internal E2E Networks fork. For contributions or modifications:

0. Create a branch for your changes
1. Before deploying in a development environment, **inform dev teams** for that environment about the upgrade
2. Test thoroughly in a E2E test environment
3. Deploy the code:
   - SCP the code to `/var/lib/one/remotes`
   - Copy to `/var/lib/one/remotes/tm/linstor` and `/var/lib/one/remotes/datastores/linstor`
   - On the OpenNebula master node, run `onehost sync -f` to push the driver to all hosts
   - **Note**: On satellite nodes, ensure `cryptsetup` and `socat` are installed on the storage side
4. Submit changes for review to the **SRE team** for rolling over to production
5. SRE team will create a ticket in [Zoho Sprints](https://sprints.zoho.com/workspace/e2enetworks#projectdetails/P14)
6. SRE team will create a new release in this repo and schedule a rollout to production based on the Sprint ticket

## License

This project maintains the same license as the upstream LINBIT addon-linstor project.
