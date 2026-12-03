/**
 * Sample ``cluster_health.ha`` payloads for tests and screenshots.
 * Produced by the backend parsers from backend/tests/fixtures/ha_status.
 */

export const HA_HEALTHY = {
  "available": true,
  "method": "bolt:ovca1.example.com",
  "level": "healthy",
  "error": null,
  "pcs": {
    "parsed": true,
    "level": "healthy",
    "problems": [],
    "error": null,
    "cluster_name": "ovca",
    "stack": "corosync (Pacemaker is running)",
    "dc": "ovca1.example.com",
    "dc_version": "2.1.7-5.el9-0f7f88312",
    "quorum": true,
    "last_updated": "Wed Dec  2 17:00:00 2026 on ovca1.example.com",
    "nodes_configured": 2,
    "resources_configured": 7,
    "resources_disabled": null,
    "nodes": [
      {
        "name": "ovca1.example.com",
        "state": "online",
        "level": "healthy"
      },
      {
        "name": "ovca2.example.com",
        "state": "online",
        "level": "healthy"
      }
    ],
    "resources": [
      {
        "name": "drbd_ca-clone",
        "agent": null,
        "state": "Promoted",
        "role": null,
        "node": "ovca1.example.com",
        "nodes": [
          "ovca1.example.com"
        ],
        "group": null,
        "clone": "drbd_ca-clone",
        "promotable": true,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Promoted: [ ovca1.example.com ]"
      },
      {
        "name": "drbd_ca-clone",
        "agent": null,
        "state": "Unpromoted",
        "role": null,
        "node": "ovca2.example.com",
        "nodes": [
          "ovca2.example.com"
        ],
        "group": null,
        "clone": "drbd_ca-clone",
        "promotable": true,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Unpromoted: [ ovca2.example.com ]"
      },
      {
        "name": "ca_fs",
        "agent": "ocf:heartbeat:Filesystem",
        "state": "Started",
        "role": null,
        "node": "ovca1.example.com",
        "nodes": [
          "ovca1.example.com"
        ],
        "group": "ca_group",
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Started ovca1.example.com"
      },
      {
        "name": "ca_vip",
        "agent": "ocf:heartbeat:IPaddr2",
        "state": "Started",
        "role": null,
        "node": "ovca1.example.com",
        "nodes": [
          "ovca1.example.com"
        ],
        "group": "ca_group",
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Started ovca1.example.com"
      },
      {
        "name": "puppetserver",
        "agent": "systemd:puppetserver",
        "state": "Started",
        "role": null,
        "node": "ovca1.example.com",
        "nodes": [
          "ovca1.example.com"
        ],
        "group": "ca_group",
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Started ovca1.example.com"
      },
      {
        "name": "fence_ovca1",
        "agent": "stonith:fence_vmware_rest",
        "state": "Started",
        "role": null,
        "node": "ovca2.example.com",
        "nodes": [
          "ovca2.example.com"
        ],
        "group": null,
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Started ovca2.example.com"
      },
      {
        "name": "fence_ovca2",
        "agent": "stonith:fence_vmware_rest",
        "state": "Started",
        "role": null,
        "node": "ovca1.example.com",
        "nodes": [
          "ovca1.example.com"
        ],
        "group": null,
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Started ovca1.example.com"
      }
    ],
    "failed_actions": [],
    "daemons": [
      {
        "name": "corosync",
        "state": "active/enabled",
        "level": "healthy"
      },
      {
        "name": "pacemaker",
        "state": "active/enabled",
        "level": "healthy"
      },
      {
        "name": "pcsd",
        "state": "active/enabled",
        "level": "healthy"
      }
    ],
    "warnings": [],
    "online": [
      "ovca1.example.com",
      "ovca2.example.com"
    ],
    "offline": [],
    "primary_node": "ovca1.example.com",
    "drbd_promoted": "ovca1.example.com",
    "vip_node": "ovca1.example.com",
    "healthy": true,
    "summary": "primary=ovca1.example.com online=ovca1.example.com,ovca2.example.com",
    "raw": "Cluster name: ovca\nCluster Summary:\n  * Stack: corosync (Pacemaker is running)\n  * Current DC: ovca1.example.com (version 2.1.7-5.el9-0f7f88312) - partition with quorum\n  * Last updated: Wed Dec  2 17:00:00 2026 on ovca1.example.com\n  * Last change:  Tue Dec  1 10:00:00 2026 by root via cibadmin on ovca1.example.com\n  * 2 nodes configured\n  * 7 resource instances configured\n\nNode List:\n  * Online: [ ovca1.example.com ovca2.example.com ]\n\nFull List of Resources:\n  * Clone Set: drbd_ca-clone [drbd_ca] (promotable):\n    * Promoted: [ ovca1.example.com ]\n    * Unpromoted: [ ovca2.example.com ]\n  * Resource Group: ca_group:\n    * ca_fs\t(ocf:heartbeat:Filesystem):\t Started ovca1.example.com\n    * ca_vip\t(ocf:heartbeat:IPaddr2):\t Started ovca1.example.com\n    * puppetserver\t(systemd:puppetserver):\t Started ovca1.example.com\n  * fence_ovca1\t(stonith:fence_vmware_rest):\t Started ovca2.example.com\n  * fence_ovca2\t(stonith:fence_vmware_rest):\t Started ovca1.example.com\n\nDaemon Status:\n  corosync: active/enabled\n  pacemaker: active/enabled\n  pcsd: active/enabled\n",
    "command": "pcs status (via Bolt on ovca1.example.com)"
  },
  "corosync": {
    "parsed": true,
    "level": "healthy",
    "problems": [],
    "error": null,
    "links": {
      "parsed": true,
      "level": "healthy",
      "error": null,
      "local_node_id": 1,
      "transport": "knet",
      "links": [
        {
          "kind": "link",
          "id": 0,
          "transport": "udp",
          "address": "192.0.2.11",
          "status_text": null,
          "peers": [
            {
              "nodeid": 1,
              "status": "this node",
              "level": "neutral",
              "detail": "localhost"
            },
            {
              "nodeid": 2,
              "status": "connected",
              "level": "healthy",
              "detail": "connected"
            }
          ],
          "level": "healthy"
        },
        {
          "kind": "link",
          "id": 1,
          "transport": "udp",
          "address": "198.51.100.11",
          "status_text": null,
          "peers": [
            {
              "nodeid": 1,
              "status": "this node",
              "level": "neutral",
              "detail": "localhost"
            },
            {
              "nodeid": 2,
              "status": "connected",
              "level": "healthy",
              "detail": "connected"
            }
          ],
          "level": "healthy"
        }
      ]
    },
    "quorum": {
      "parsed": true,
      "level": "healthy",
      "error": null,
      "quorate": true,
      "provider": "corosync_votequorum",
      "node_count": 2,
      "node_id": 1,
      "ring_id": "1.2d",
      "expected_votes": 2,
      "highest_expected": 2,
      "total_votes": 2,
      "quorum": 1,
      "activity_blocked": false,
      "flags": [
        "2Node",
        "Quorate",
        "WaitForAll"
      ],
      "members": [
        {
          "nodeid": 1,
          "votes": 1,
          "qdevice": null,
          "name": "ovca1.example.com",
          "local": true
        },
        {
          "nodeid": 2,
          "votes": 1,
          "qdevice": null,
          "name": "ovca2.example.com",
          "local": false
        }
      ]
    },
    "raw": "$ corosync-cfgtool -s (via Bolt on ovca1.example.com)\nLocal node ID 1, transport knet\nLINK ID 0 udp\n\taddr\t= 192.0.2.11\n\tstatus:\n\t\tnodeid:          1:\tlocalhost\n\t\tnodeid:          2:\tconnected\nLINK ID 1 udp\n\taddr\t= 198.51.100.11\n\tstatus:\n\t\tnodeid:          1:\tlocalhost\n\t\tnodeid:          2:\tconnected\n\n$ corosync-quorumtool -s (via Bolt on ovca1.example.com)\nQuorum information\n------------------\nDate:             Wed Dec  2 17:00:00 2026\nQuorum provider:  corosync_votequorum\nNodes:            2\nNode ID:          1\nRing ID:          1.2d\nQuorate:          Yes\n\nVotequorum information\n----------------------\nExpected votes:   2\nHighest expected: 2\nTotal votes:      2\nQuorum:           1  \nFlags:            2Node Quorate WaitForAll \n\nMembership information\n----------------------\n    Nodeid      Votes Name\n         1          1 ovca1.example.com (local)\n         2          1 ovca2.example.com\n",
    "command": "corosync-cfgtool -s; corosync-quorumtool -s"
  },
  "drbd": {
    "parsed": true,
    "level": "healthy",
    "problems": [],
    "error": null,
    "format": "drbd9",
    "resources": [
      {
        "name": "ca_data",
        "role": "Primary",
        "suspended": null,
        "quorum": null,
        "volumes": [
          {
            "volume": "0",
            "disk": "UpToDate",
            "quorum": null,
            "client": null,
            "sync_percent": null,
            "level": "healthy"
          }
        ],
        "peers": [
          {
            "name": "ovca2.example.com",
            "role": "Secondary",
            "connection": "Connected",
            "congested": null,
            "volumes": [
              {
                "volume": "0",
                "peer_disk": "UpToDate",
                "replication": null,
                "sync_percent": null,
                "resync_suspended": null,
                "level": "healthy"
              }
            ],
            "connection_level": "healthy",
            "level": "healthy"
          }
        ],
        "role_level": "healthy",
        "level": "healthy"
      }
    ],
    "local_role": "Primary",
    "raw": "ca_data role:Primary\n  disk:UpToDate\n  ovca2.example.com role:Secondary\n    peer-disk:UpToDate\n",
    "command": "drbdadm status (via Bolt on ovca1.example.com)"
  }
};

export const HA_DEGRADED = {
  "available": true,
  "method": "bolt:ovca1.example.com",
  "level": "critical",
  "error": null,
  "pcs": {
    "parsed": true,
    "level": "critical",
    "problems": [
      {
        "level": "degraded",
        "text": "Node ovca2.example.com is OFFLINE"
      },
      {
        "level": "degraded",
        "text": "Resource drbd_ca-clone is Stopped on ovca2.example.com"
      },
      {
        "level": "critical",
        "text": "Resource puppetserver is FAILED on ovca1.example.com"
      },
      {
        "level": "critical",
        "text": "Resource fence_ovca1 is Stopped"
      },
      {
        "level": "degraded",
        "text": "2 failed resource actions recorded (clear with 'pcs resource cleanup' once fixed)"
      },
      {
        "level": "degraded",
        "text": "Daemon pcsd is inactive/enabled"
      }
    ],
    "error": null,
    "cluster_name": "ovca",
    "stack": "corosync (Pacemaker is running)",
    "dc": "ovca1.example.com",
    "dc_version": "2.1.7-5.el9-0f7f88312",
    "quorum": true,
    "last_updated": "Wed Dec  2 17:05:00 2026 on ovca1.example.com",
    "nodes_configured": 2,
    "resources_configured": 7,
    "resources_disabled": 1,
    "nodes": [
      {
        "name": "ovca1.example.com",
        "state": "online",
        "level": "healthy"
      },
      {
        "name": "ovca2.example.com",
        "state": "offline",
        "level": "degraded"
      }
    ],
    "resources": [
      {
        "name": "drbd_ca-clone",
        "agent": null,
        "state": "Promoted",
        "role": null,
        "node": "ovca1.example.com",
        "nodes": [
          "ovca1.example.com"
        ],
        "group": null,
        "clone": "drbd_ca-clone",
        "promotable": true,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Promoted: [ ovca1.example.com ]"
      },
      {
        "name": "drbd_ca-clone",
        "agent": null,
        "state": "Stopped",
        "role": null,
        "node": "ovca2.example.com",
        "nodes": [
          "ovca2.example.com"
        ],
        "group": null,
        "clone": "drbd_ca-clone",
        "promotable": true,
        "unmanaged": false,
        "disabled": false,
        "level": "degraded",
        "detail": "Stopped: [ ovca2.example.com ]"
      },
      {
        "name": "ca_fs",
        "agent": "ocf:heartbeat:Filesystem",
        "state": "Started",
        "role": null,
        "node": "ovca1.example.com",
        "nodes": [
          "ovca1.example.com"
        ],
        "group": "ca_group",
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Started ovca1.example.com"
      },
      {
        "name": "ca_vip",
        "agent": "ocf:heartbeat:IPaddr2",
        "state": "Started",
        "role": null,
        "node": "ovca1.example.com",
        "nodes": [
          "ovca1.example.com"
        ],
        "group": "ca_group",
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Started ovca1.example.com"
      },
      {
        "name": "puppetserver",
        "agent": "systemd:puppetserver",
        "state": "FAILED",
        "role": null,
        "node": "ovca1.example.com",
        "nodes": [
          "ovca1.example.com"
        ],
        "group": "ca_group",
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": false,
        "level": "critical",
        "detail": "FAILED ovca1.example.com"
      },
      {
        "name": "fence_ovca1",
        "agent": "stonith:fence_vmware_rest",
        "state": "Stopped",
        "role": null,
        "node": null,
        "nodes": [],
        "group": null,
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": false,
        "level": "critical",
        "detail": "Stopped"
      },
      {
        "name": "fence_ovca2",
        "agent": "stonith:fence_vmware_rest",
        "state": "Started",
        "role": null,
        "node": "ovca1.example.com",
        "nodes": [
          "ovca1.example.com"
        ],
        "group": null,
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": false,
        "level": "healthy",
        "detail": "Started ovca1.example.com"
      },
      {
        "name": "maint_report",
        "agent": "ocf:heartbeat:Dummy",
        "state": "Stopped",
        "role": null,
        "node": null,
        "nodes": [],
        "group": null,
        "clone": null,
        "promotable": false,
        "unmanaged": false,
        "disabled": true,
        "level": "neutral",
        "detail": "Stopped (disabled)"
      }
    ],
    "failed_actions": [
      {
        "resource": "puppetserver",
        "operation": "30s-interval monitor",
        "node": "ovca1.example.com",
        "reason": "not running",
        "exit_reason": null,
        "when": "Wed Dec  2 16:58:10 2026",
        "raw": "puppetserver 30s-interval monitor on ovca1.example.com returned 'not running' at Wed Dec  2 16:58:10 2026 after 21ms"
      },
      {
        "resource": "fence_ovca1",
        "operation": "start",
        "node": "ovca1.example.com",
        "reason": "error",
        "exit_reason": "Unable to connect to vCenter",
        "when": "Wed Dec  2 16:57:01 2026",
        "raw": "fence_ovca1 start on ovca1.example.com returned 'error' (Unable to connect to vCenter) at Wed Dec  2 16:57:01 2026 after 20.004s"
      }
    ],
    "daemons": [
      {
        "name": "corosync",
        "state": "active/enabled",
        "level": "healthy"
      },
      {
        "name": "pacemaker",
        "state": "active/enabled",
        "level": "healthy"
      },
      {
        "name": "pcsd",
        "state": "inactive/enabled",
        "level": "degraded"
      }
    ],
    "warnings": [],
    "online": [
      "ovca1.example.com"
    ],
    "offline": [
      "ovca2.example.com"
    ],
    "primary_node": "ovca1.example.com",
    "drbd_promoted": "ovca1.example.com",
    "vip_node": "ovca1.example.com",
    "healthy": false,
    "summary": "primary=ovca1.example.com online=ovca1.example.com",
    "raw": "Cluster name: ovca\nCluster Summary:\n  * Stack: corosync (Pacemaker is running)\n  * Current DC: ovca1.example.com (version 2.1.7-5.el9-0f7f88312) - partition with quorum\n  * Last updated: Wed Dec  2 17:05:00 2026 on ovca1.example.com\n  * Last change:  Wed Dec  2 16:58:12 2026 by hacluster via crmd on ovca1.example.com\n  * 2 nodes configured\n  * 7 resource instances configured (1 DISABLED)\n\nNode List:\n  * Online: [ ovca1.example.com ]\n  * OFFLINE: [ ovca2.example.com ]\n\nFull List of Resources:\n  * Clone Set: drbd_ca-clone [drbd_ca] (promotable):\n    * Promoted: [ ovca1.example.com ]\n    * Stopped: [ ovca2.example.com ]\n  * Resource Group: ca_group:\n    * ca_fs\t(ocf:heartbeat:Filesystem):\t Started ovca1.example.com\n    * ca_vip\t(ocf:heartbeat:IPaddr2):\t Started ovca1.example.com\n    * puppetserver\t(systemd:puppetserver):\t FAILED ovca1.example.com\n  * fence_ovca1\t(stonith:fence_vmware_rest):\t Stopped\n  * fence_ovca2\t(stonith:fence_vmware_rest):\t Started ovca1.example.com\n  * maint_report\t(ocf:heartbeat:Dummy):\t Stopped (disabled)\n\nFailed Resource Actions:\n  * puppetserver 30s-interval monitor on ovca1.example.com returned 'not running' at Wed Dec  2 16:58:10 2026 after 21ms\n  * fence_ovca1 start on ovca1.example.com returned 'error' (Unable to connect to vCenter) at Wed Dec  2 16:57:01 2026 after 20.004s\n\nDaemon Status:\n  corosync: active/enabled\n  pacemaker: active/enabled\n  pcsd: inactive/enabled\n",
    "command": "pcs status (via Bolt on ovca1.example.com)"
  },
  "corosync": {
    "parsed": true,
    "level": "critical",
    "problems": [
      {
        "level": "degraded",
        "text": "Only 1 of 2 expected quorum votes present"
      },
      {
        "level": "critical",
        "text": "Link 0: node 2 is DISCONNECTED"
      }
    ],
    "error": null,
    "links": {
      "parsed": true,
      "level": "critical",
      "error": null,
      "local_node_id": 1,
      "transport": "knet",
      "links": [
        {
          "kind": "link",
          "id": 0,
          "transport": "udp",
          "address": "192.0.2.11",
          "status_text": null,
          "peers": [
            {
              "nodeid": 1,
              "status": "this node",
              "level": "neutral",
              "detail": "localhost"
            },
            {
              "nodeid": 2,
              "status": "disconnected",
              "level": "critical",
              "detail": "disconnected"
            }
          ],
          "level": "critical"
        }
      ]
    },
    "quorum": {
      "parsed": true,
      "level": "degraded",
      "error": null,
      "quorate": true,
      "provider": "corosync_votequorum",
      "node_count": 1,
      "node_id": 1,
      "ring_id": "1.2e",
      "expected_votes": 2,
      "highest_expected": 2,
      "total_votes": 1,
      "quorum": 1,
      "activity_blocked": false,
      "flags": [
        "2Node",
        "Quorate",
        "WaitForAll"
      ],
      "members": [
        {
          "nodeid": 1,
          "votes": 1,
          "qdevice": null,
          "name": "ovca1.example.com",
          "local": true
        }
      ]
    },
    "raw": "$ corosync-cfgtool -s (via Bolt on ovca1.example.com)\nLocal node ID 1, transport knet\nLINK ID 0 udp\n\taddr\t= 192.0.2.11\n\tstatus:\n\t\tnodeid:          1:\tlocalhost\n\t\tnodeid:          2:\tdisconnected\n\n$ corosync-quorumtool -s (via Bolt on ovca1.example.com)\nQuorum information\n------------------\nDate:             Wed Dec  2 17:05:00 2026\nQuorum provider:  corosync_votequorum\nNodes:            1\nNode ID:          1\nRing ID:          1.2e\nQuorate:          Yes\n\nVotequorum information\n----------------------\nExpected votes:   2\nHighest expected: 2\nTotal votes:      1\nQuorum:           1  \nFlags:            2Node Quorate WaitForAll \n\nMembership information\n----------------------\n    Nodeid      Votes Name\n         1          1 ovca1.example.com (local)\n",
    "command": "corosync-cfgtool -s; corosync-quorumtool -s"
  },
  "drbd": {
    "parsed": true,
    "level": "critical",
    "problems": [
      {
        "level": "critical",
        "text": "ca_data: connection to ovca2.example.com is StandAlone — replication stopped (often after split-brain)"
      },
      {
        "level": "degraded",
        "text": "ca_logs volume 0: resync SyncSource with ovca2.example.com (42.2% done)"
      }
    ],
    "error": null,
    "format": "drbd9",
    "resources": [
      {
        "name": "ca_data",
        "role": "Primary",
        "suspended": null,
        "quorum": null,
        "volumes": [
          {
            "volume": "0",
            "disk": "UpToDate",
            "quorum": null,
            "client": null,
            "sync_percent": null,
            "level": "healthy"
          }
        ],
        "peers": [
          {
            "name": "ovca2.example.com",
            "role": null,
            "connection": "StandAlone",
            "congested": null,
            "volumes": [],
            "connection_level": "critical",
            "level": "critical"
          }
        ],
        "role_level": "healthy",
        "level": "critical"
      },
      {
        "name": "ca_logs",
        "role": "Primary",
        "suspended": null,
        "quorum": null,
        "volumes": [
          {
            "volume": "0",
            "disk": "UpToDate",
            "quorum": null,
            "client": null,
            "sync_percent": null,
            "level": "healthy"
          }
        ],
        "peers": [
          {
            "name": "ovca2.example.com",
            "role": "Secondary",
            "connection": "Connected",
            "congested": null,
            "volumes": [
              {
                "volume": "0",
                "peer_disk": "Inconsistent",
                "replication": "SyncSource",
                "sync_percent": 42.2,
                "resync_suspended": null,
                "level": "degraded"
              }
            ],
            "connection_level": "healthy",
            "level": "degraded"
          }
        ],
        "role_level": "healthy",
        "level": "degraded"
      }
    ],
    "local_role": "Primary",
    "raw": "ca_data role:Primary\n  disk:UpToDate\n  ovca2.example.com connection:StandAlone\n\nca_logs role:Primary\n  disk:UpToDate\n  ovca2.example.com role:Secondary\n    replication:SyncSource peer-disk:Inconsistent done:42.17\n",
    "command": "drbdadm status (via Bolt on ovca1.example.com)"
  }
};

export const HA_UNPARSED = {
  "available": false,
  "method": "bolt:ovca1.example.com",
  "level": "unknown",
  "error": "Could not interpret Pacemaker status output (unexpected format or command error): Error: error running crm_mon, is pacemaker running?",
  "pcs": {
    "parsed": false,
    "level": "unknown",
    "problems": [],
    "error": "Could not interpret Pacemaker status output (unexpected format or command error): Error: error running crm_mon, is pacemaker running?",
    "cluster_name": null,
    "stack": null,
    "dc": null,
    "dc_version": null,
    "quorum": null,
    "last_updated": null,
    "nodes_configured": null,
    "resources_configured": null,
    "resources_disabled": null,
    "nodes": [],
    "resources": [],
    "failed_actions": [],
    "daemons": [],
    "warnings": [],
    "online": [],
    "offline": [],
    "primary_node": null,
    "drbd_promoted": null,
    "vip_node": null,
    "healthy": false,
    "summary": "Could not interpret Pacemaker status output (unexpected format or command error): Error: error running crm_mon, is pacemaker running?",
    "raw": "Error: error running crm_mon, is pacemaker running?\n  crm_mon: Connection to cluster failed: Connection refused\n",
    "command": "pcs status (via Bolt on ovca1.example.com)"
  },
  "corosync": {
    "parsed": false,
    "level": "unknown",
    "problems": [],
    "error": "corosync-cfgtool is not available on this host: bash: corosync-cfgtool: command not found\nCould not interpret corosync-quorumtool output (unexpected format or command error): Cannot initialize QUORUM service",
    "links": {
      "parsed": false,
      "level": "unknown",
      "error": "corosync-cfgtool is not available on this host: bash: corosync-cfgtool: command not found",
      "local_node_id": null,
      "transport": null,
      "links": []
    },
    "quorum": {
      "parsed": false,
      "level": "unknown",
      "error": "Could not interpret corosync-quorumtool output (unexpected format or command error): Cannot initialize QUORUM service",
      "quorate": null,
      "provider": null,
      "node_count": null,
      "node_id": null,
      "ring_id": null,
      "expected_votes": null,
      "highest_expected": null,
      "total_votes": null,
      "quorum": null,
      "activity_blocked": false,
      "flags": [],
      "members": []
    },
    "raw": "$ corosync-cfgtool -s (via Bolt on ovca1.example.com)\nbash: corosync-cfgtool: command not found\n\n$ corosync-quorumtool -s (via Bolt on ovca1.example.com)\nCannot initialize QUORUM service\n",
    "command": "corosync-cfgtool -s; corosync-quorumtool -s"
  },
  "drbd": {
    "parsed": false,
    "level": "unknown",
    "problems": [],
    "error": "Could not interpret drbdadm status output (unexpected format or command error): 'ca_data' not defined in your config (for this host).",
    "format": null,
    "resources": [],
    "local_role": null,
    "raw": "'ca_data' not defined in your config (for this host).\n",
    "command": "drbdadm status (via Bolt on ovca1.example.com)"
  }
};
