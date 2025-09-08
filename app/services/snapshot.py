import asyncpg
from typing import List, Dict


from app.config import settings


async def fetch_pms_snapshot() -> List[Dict]:
    conn = await asyncpg.connect(settings.pms_db_url)
    document = []

    try:
        # Fetch departments
        departments = await conn.fetch(
            "SELECT id, department_name, department_description FROM basedata_department"
        )

        for dept in departments:
            document.append(
                {
                    "type": "department",
                    "id": str(dept["id"]),
                    "name": dept["department_name"],
                    "description": dept["department_description"],
                }
            )

            # Positions & Users
            positions = await conn.fetch(
                """
                SELECT p.id, p.position_name, p.position_description,
                    u.id AS user_id, u.first_name, u.last_name, u.email
                FROM basedata_position p
                LEFT JOIN users_user u ON p.id = u.position_id
                WHERE p.department_id = $1
                """,
                dept["id"],
            )
            for pos in positions:
                document.append(
                    {
                        "type": "position",
                        "id": str(pos["id"]),
                        "department": {
                            "id": str(dept["id"]),
                            "name": dept["department_name"],
                        },
                        "name": pos["position_name"],
                        "description": pos["position_description"],
                        "user": {
                            "id": str(pos["user_id"]) if pos["user_id"] else "",
                            "full_name": (
                                f"{pos['first_name']} {pos['last_name']}"
                                if pos["user_id"]
                                else ""
                            ),
                            "email": pos["email"] if pos["user_id"] else "",
                        },
                        "parent_type": "department",
                        "parent_id": str(dept["id"]),
                    }
                )

            # KSIs
            ksis = await conn.fetch(
                """
                SELECT id, ksi_name, ksi_description, status, start_date, end_date
                FROM tasks_ksi
                WHERE department_id = $1
                """,
                dept["id"],
            )

            for ksi in ksis:
                document.append(
                    {
                        "type": "ksi",
                        "id": str(ksi["id"]),
                        "name": ksi["ksi_name"],
                        "description": ksi["ksi_description"],
                        "status": ksi["status"],
                        "start_date": ksi["start_date"],
                        "end_date": ksi["end_date"],
                        "owning_department": {
                            "id": str(dept["id"]),
                            "name": dept["department_name"],
                        },
                        "parent": {
                            "type": "department",
                            "id": str(dept["id"]),
                            "name": dept["department_name"],
                        },
                    }
                )

                # Milestones
                milestones = await conn.fetch(
                    """
                    SELECT id, milestone_name, milestone_description, status, start_date, end_date
                    FROM tasks_milestone
                    WHERE ksi_id = $1
                    """,
                    ksi["id"],
                )
                for milestone in milestones:
                    document.append(
                        {
                            "type": "milestone",
                            "id": str(milestone["id"]),
                            "name": milestone["milestone_name"],
                            "description": milestone["milestone_description"],
                            "status": milestone["status"],
                            "start_date": milestone["start_date"],
                            "end_date": milestone["end_date"],
                            "ksi": {
                                "id": str(ksi["id"]),
                                "name": ksi["ksi_name"],
                            },
                            "owning_department": {
                                "id": str(dept["id"]),
                                "name": dept["department_name"],
                            },
                            "parent": {
                                "type": "ksi",
                                "id": str(ksi["id"]),
                                "name": ksi["ksi_name"],
                            },
                        }
                    )

                    # KPIs
                    kpis = await conn.fetch(
                        """
                        SELECT id, kpi_name, kpi_description, planned_kpi, achieved_kpi, status, start_date, end_date
                        FROM tasks_kpi
                        WHERE milestone_id = $1
                        """,
                        milestone["id"],
                    )

                    for kpi in kpis:
                        document.append(
                            {
                                "type": "kpi",
                                "id": str(kpi["id"]),
                                "name": kpi["kpi_name"],
                                "description": kpi["kpi_description"],
                                "planned_kpi": kpi["planned_kpi"],
                                "achieved_kpi": kpi["achieved_kpi"],
                                "status": kpi["status"],
                                "start_date": kpi["start_date"],
                                "end_date": kpi["end_date"],
                                "milestone": {
                                    "id": str(milestone["id"]),
                                    "name": milestone["milestone_name"],
                                },
                                "ksi": {
                                    "id": str(ksi["id"]),
                                    "name": ksi["ksi_name"],
                                },
                                "owning_department": {
                                    "id": str(dept["id"]),
                                    "name": dept["department_name"],
                                },
                                "parent": {
                                    "type": "milestone",
                                    "id": str(milestone["id"]),
                                    "name": milestone["milestone_name"],
                                },
                            }
                        )

                        # Major Activities
                        major_activities = await conn.fetch(
                            """
                            SELECT ma.id, ma.major_activity_name, ma.major_activity_description, ma.status, ma.start_date, ma.end_date,
                                    d.id AS assigned_department_id, d.department_name as assigned_department_name
                            FROM tasks_major_activity ma
                            LEFT JOIN basedata_department d ON ma.department_id = d.id
                            WHERE ma.kpi_id = $1
                            """,
                            kpi["id"],
                        )
                        for ma in major_activities:
                            document.append(
                                {
                                    "type": "major_activity",
                                    "id": str(ma["id"]),
                                    "name": ma["major_activity_name"],
                                    "description": ma["major_activity_description"],
                                    "status": ma["status"],
                                    "start_date": ma["start_date"],
                                    "end_date": ma["end_date"],
                                    "assigned_department": {
                                        "id": str(
                                            ma["assigned_department_id"]
                                            if ma["assigned_department_id"]
                                            else None
                                        ),
                                        "name": (
                                            ma["assigned_department_name"]
                                            if ma["assigned_department_name"]
                                            else None
                                        ),
                                    },
                                    "kpi": {
                                        "id": str(kpi["id"]),
                                        "name": kpi["kpi_name"],
                                    },
                                    "milestone": {
                                        "id": str(milestone["id"]),
                                        "name": milestone["milestone_name"],
                                    },
                                    "ksi": {
                                        "id": str(ksi["id"]),
                                        "name": ksi["ksi_name"],
                                    },
                                    "owning_department": {
                                        "id": str(dept["id"]),
                                        "name": dept["department_name"],
                                    },
                                    "parent": {
                                        "type": "kpi",
                                        "id": str(kpi["id"]),
                                        "name": kpi["kpi_name"],
                                    },
                                }
                            )

                            # Tasks
                            tasks = await conn.fetch(
                                """
                                SELECT t.id, t.task_name, t.task_description, t.status, t.start_date, t.end_date,
                                       t.id AS assigned_department_id, d.department_name as assigned_department_name,
                                       p.id AS position_id, p.position_name,
                                       u.id AS user_id, u.first_name, u.last_name, u.email
                                FROM tasks_task t
                                LEFT JOIN basedata_department d ON t.department_id = d.id
                                LEFT JOIN basedata_position p ON t.position_id = p.id
                                LEFT JOIN users_user u ON p.id = u.position_id
                                WHERE major_activity_id = $1
                                """,
                                ma["id"],
                            )
                            for task in tasks:
                                document.append(
                                    {
                                        "type": "task",
                                        "id": str(task["id"]),
                                        "name": task["task_name"],
                                        "description": task["task_description"],
                                        "status": task["status"],
                                        "start_date": task["start_date"],
                                        "end_date": task["end_date"],
                                        "assigned_department": {
                                            "id": str(
                                                task["assigned_department_id"]
                                                if task["assigned_department_id"]
                                                else None
                                            ),
                                            "name": (
                                                task["assigned_department_name"]
                                                if task["assigned_department_name"]
                                                else None
                                            ),
                                        },
                                        "position": {
                                            "id": str(
                                                task["position_id"]
                                                if task["position_id"]
                                                else None
                                            ),
                                            "name": (
                                                task["position_name"]
                                                if task["position_name"]
                                                else None
                                            ),
                                            "user": {
                                                "id": str(
                                                    task["user_id"]
                                                    if task["user_id"]
                                                    else None
                                                ),
                                                "full_name": (
                                                    f"{task['first_name']} {task['last_name']}"
                                                    if task["user_id"]
                                                    else None
                                                ),
                                                "email": (
                                                    task["email"]
                                                    if task["user_id"]
                                                    else None
                                                ),
                                            },
                                        },
                                        "major_activity": {
                                            "id": str(ma["id"]),
                                            "name": ma["major_activity_name"],
                                        },
                                        "kpi": {
                                            "id": str(kpi["id"]),
                                            "name": kpi["kpi_name"],
                                        },
                                        "milestone": {
                                            "id": str(milestone["id"]),
                                            "name": milestone["milestone_name"],
                                        },
                                        "ksi": {
                                            "id": str(ksi["id"]),
                                            "name": ksi["ksi_name"],
                                        },
                                        "owning_department": {
                                            "id": str(dept["id"]),
                                            "name": dept["department_name"],
                                        },
                                        "parent": {
                                            "type": "major_activity",
                                            "id": str(ma["id"]),
                                            "name": ma["major_activity_name"],
                                        },
                                    }
                                )

            # # External Major Activities
            # external_major_activities = await conn.fetch(
            #     """
            #     SELECT id, major_activity_name, major_activity_description, status, start_date, end_date,
            #             d.id AS assigned_department_id, d.department_name as assigned_department_name
            #     FROM tasks_major_activity
            #     LEFT JOIN basedata_department d ON tasks_major_activity.department_id = d.id
            #     WHERE department_id = $1
            #     """,
            #     dept["id"],
            # )
            # for ma in external_major_activities:
            #     document.append(
            #         {
            #             "type": "major_activity",
            #             "id": str(ma["id"]),
            #             "name": ma["activity_name"],
            #             "description": ma["activity_description"],
            #             "status": ma["status"],
            #             "start_date": ma["start_date"],
            #             "end_date": ma["end_date"],
            #             "assigned_department": {
            #                 "id": str(dept["id"]),
            #                 "name": (dept["department_name"]),
            #             },
            #             "kpi": {
            #                 "id": str(ma["kpi_id"]),
            #                 "name": str(ma["kpi_name"]),
            #             },
            #             "milestone": {
            #                 "id": str(ma["milestone_id"]),
            #                 "name": str(ma["milestone_name"]),
            #             },
            #             "ksi": {
            #                 "id": str(ma["ksi_id"]),
            #                 "name": str(ma["ksi_name"]),
            #             },
            #             "owning_department": {
            #                 "id": str(dept["id"]),
            #                 "name": (dept["department_name"]),
            #             },
            #             "parent": {
            #                 "type": "kpi",
            #                 "id": str(ma["kpi_id"]),
            #                 "name": str(ma["kpi_name"]),
            #             },
            #         }
            #     )

            #     # Fetch tasks
            #     tasks = await conn.fetch(
            #         """
            #         SELECT id, task_name, task_description, status, start_date, end_date
            #         FROM tasks_task
            #         WHERE major_activity_id = $1
            #         """,
            #         ma["id"],
            #     )
            #     for task in tasks:
            #         document.append(
            #             {
            #                 "type": "task",
            #                 "id": str(task["id"]),
            #                 "name": task["task_name"],
            #                 "description": task["task_description"],
            #                 "status": task["status"],
            #                 "start_date": task["start_date"],
            #                 "end_date": task["end_date"],
            #                 "position": {
            #                     "id": str(
            #                         task["position_id"] if task["position_id"] else None
            #                     ),
            #                     "name": (
            #                         task["position_name"]
            #                         if task["position_name"]
            #                         else None
            #                     ),
            #                     "user": {
            #                         "id": str(
            #                             task["user_id"] if task["user_id"] else None
            #                         ),
            #                         "full_name": (
            #                             f"{task['first_name']} {task['last_name']}"
            #                             if task["user_id"]
            #                             else None
            #                         ),
            #                         "email": (
            #                             task["email"] if task["user_id"] else None
            #                         ),
            #                     },
            #                 },
            #                 "assigned_department": {
            #                     "id": str(dept["id"]),
            #                     "name": (dept["department_name"]),
            #                 },
            #                 "major_activity": {
            #                     "id": str(ma["id"]),
            #                     "name": str(ma["major_activity_name"]),
            #                 },
            #                 "kpi": {
            #                     "id": str(ma["kpi_id"]),
            #                     "name": str(ma["kpi_name"]),
            #                 },
            #                 "milestone": {
            #                     "id": str(ma["milestone_id"]),
            #                     "name": str(ma["milestone_name"]),
            #                 },
            #                 "ksi": {
            #                     "id": str(ma["ksi_id"]),
            #                     "name": str(ma["ksi_name"]),
            #                 },
            #                 "owning_department": {
            #                     "id": str(ma["assigning_department_id"]),
            #                     "name": str(ma["assigning_department_name"]),
            #                 },
            #                 "parent": {
            #                     "type": "major_activity",
            #                     "id": str(ma["id"]),
            #                     "name": str(ma["major_activity_name"]),
            #                 },
            #             }
            #         )

            # # Fetch external tasks
            # external_tasks = await conn.fetch(
            #     """
            #     SELECT t.id, t.task_name, t.task_description, t.status,t.status, t.start_date, t.end_date,
            #         t.department_id, d.department_name
            #     FROM tasks_task t
            #     LEFT JOIN basedata_department d ON t.department_id = d.id
            #     WHERE t.department_id = $1
            #     """,
            #     dept["id"],
            # )
            # for task in external_tasks:
            #     document.append(
            #         {
            #             "type": "task",
            #             "id": str(task["id"]),
            #             "name": task["task_name"],
            #             "description": task["task_description"],
            #             "status": task["status"],
            #             "start_date": task["start_date"],
            #             "end_date": task["end_date"],
            #             "position": {
            #                 "id": str(
            #                     task["position_id"] if task["position_id"] else None
            #                 ),
            #                 "name": (
            #                     task["position_name"] if task["position_name"] else None
            #                 ),
            #                 "user": {
            #                     "id": str(task["user_id"] if task["user_id"] else None),
            #                     "full_name": (
            #                         f"{task['first_name']} {task['last_name']}"
            #                         if task["user_id"]
            #                         else None
            #                     ),
            #                     "email": (task["email"] if task["user_id"] else None),
            #                 },
            #             },
            #             "assigned_department": {
            #                 "id": str(dept["id"]),
            #                 "name": (dept["department_name"]),
            #             },
            #             "major_activity": {
            #                 "id": str(ma["id"]),
            #                 "name": str(ma["major_activity_name"]),
            #             },
            #             "kpi": {
            #                 "id": str(ma["kpi_id"]),
            #                 "name": str(ma["kpi_name"]),
            #             },
            #             "milestone": {
            #                 "id": str(ma["milestone_id"]),
            #                 "name": str(ma["milestone_name"]),
            #             },
            #             "ksi": {
            #                 "id": str(ma["ksi_id"]),
            #                 "name": str(ma["ksi_name"]),
            #             },
            #             "owning_department": {
            #                 "id": str(ma["assigning_department_id"]),
            #                 "name": str(ma["assigning_department_name"]),
            #             },
            #             "parent": {
            #                 "type": "major_activity",
            #                 "id": str(ma["id"]),
            #                 "name": str(ma["major_activity_name"]),
            #             },
            #         }
            #     )

    finally:
        await conn.close()

    return document
