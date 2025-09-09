import asyncpg
from typing import List, Dict

from app.config import settings


async def fetch_pms_snapshot() -> List[Dict]:
    conn = await asyncpg.connect(settings.pms_db_url)
    documents: List[Dict] = []

    try:
        # Fetch all departments
        departments = await conn.fetch(
            "SELECT id, department_name, department_description FROM basedata_department"
        )

        for dept in departments:
            dept_id = dept["id"]

            # ----------------------------
            # Department Profile
            # ----------------------------
            dept_profile = {
                "type": "department_profile",
                "id": str(dept_id),
                "dept": {
                    "id": str(dept_id),
                    "name": dept["department_name"],
                    "description": dept["department_description"],
                },
                "positions": [],
                "projects_ksis": [],
                "major_activities": [],
            }

            # Positions
            positions = await conn.fetch(
                """
                SELECT p.id, p.position_name, p.position_description,
                       u.id AS user_id, u.first_name, u.last_name, u.email
                FROM basedata_position p
                LEFT JOIN users_user u ON p.id = u.position_id
                WHERE p.department_id = $1
                """,
                dept_id,
            )
            for pos in positions:
                dept_profile["positions"].append(
                    {
                        "id": str(pos["id"]),
                        "name": pos["position_name"],
                        "description": pos["position_description"],
                        "user": {
                            "id": str(pos["user_id"]) if pos["user_id"] else "",
                            "full_name": f"{pos['first_name']} {pos['last_name']}"
                            if pos["user_id"]
                            else "",
                        },
                    }
                )

            # KSIs of this dept
            ksis = await conn.fetch(
                """
                SELECT id, ksi_name, ksi_description, status, start_date, end_date
                FROM tasks_ksi
                WHERE department_id = $1
                """,
                dept_id,
            )
            for ksi in ksis:
                dept_profile["projects_ksis"].append(
                    {
                        "id": str(ksi["id"]),
                        "name": ksi["ksi_name"],
                        "description": ksi["ksi_description"],
                        "status": ksi["status"],
                        "start_date": str(ksi["start_date"]),
                        "end_date": str(ksi["end_date"]),
                    }
                )

            # Major Activities where this dept is owner or assigned
            major_activities = await conn.fetch(
                """
                SELECT ma.id, ma.major_activity_name, ma.major_activity_description,
                       ma.status, ma.start_date, ma.end_date
                FROM tasks_major_activity ma
                LEFT JOIN tasks_kpi k ON ma.kpi_id = k.id
                LEFT JOIN tasks_milestone m ON k.milestone_id = m.id
                LEFT JOIN tasks_ksi ksi ON m.ksi_id = ksi.id
                WHERE ksi.department_id = $1 OR ma.department_id = $1
                """,
                dept_id,
            )
            for ma in major_activities:
                dept_profile["major_activities"].append(
                    {
                        "id": str(ma["id"]),
                        "name": ma["major_activity_name"],
                        "description": ma["major_activity_description"],
                        "status": ma["status"],
                        "start_date": str(ma["start_date"]),
                        "end_date": str(ma["end_date"]),
                    }
                )

            documents.append(dept_profile)

            # ----------------------------
            # KSI Profiles
            # ----------------------------
            for ksi in ksis:
                ksi_profile = {
                    "type": "ksi_profile",
                    "id": str(ksi["id"]),
                    "dept": {
                        "id": str(dept_id),
                        "name": dept["department_name"],
                        "description": dept["department_description"],
                    },
                    "ksi": {
                        "id": str(ksi["id"]),
                        "name": ksi["ksi_name"],
                        "description": ksi["ksi_description"],
                        "status": ksi["status"],
                        "start_date": str(ksi["start_date"]),
                        "end_date": str(ksi["end_date"]),
                    },
                    "contributors": [],
                }

                # Collect contributors from tasks linked through milestones → kpis → majora → tasks
                contributors = await conn.fetch(
                    """
                    SELECT DISTINCT p.id AS position_id, p.position_name, p.position_description,
                                    u.id AS user_id, u.first_name, u.last_name, u.email
                    FROM tasks_task t
                    JOIN tasks_major_activity ma ON t.major_activity_id = ma.id
                    JOIN tasks_kpi k ON ma.kpi_id = k.id
                    JOIN tasks_milestone m ON k.milestone_id = m.id
                    JOIN tasks_ksi ksi ON m.ksi_id = ksi.id
                    LEFT JOIN basedata_position p ON t.position_id = p.id
                    LEFT JOIN users_user u ON p.id = u.position_id
                    WHERE ksi.id = $1
                    """,
                    ksi["id"],
                )
                for contrib in contributors:
                    ksi_profile["contributors"].append(
                        {
                            "id": str(contrib["position_id"]),
                            "name": contrib["position_name"],
                            "description": contrib["position_description"],
                            "user": {
                                "id": str(contrib["user_id"])
                                if contrib["user_id"]
                                else "",
                                "full_name": f"{contrib['first_name']} {contrib['last_name']}"
                                if contrib["user_id"]
                                else "",
                            },
                        }
                    )

                documents.append(ksi_profile)

            # ----------------------------
            # Major Activity Profiles
            # ----------------------------
            for ma in major_activities:
                majora_profile = {
                    "type": "major_activity_profile",
                    "id": str(ma["id"]),
                    "owning_dept": {
                        "id": str(dept_id),
                        "name": dept["department_name"],
                        "description": dept["department_description"],
                    },
                    "assigned_dept": None,
                    "ksi": None,
                    "majora": {
                        "id": str(ma["id"]),
                        "name": ma["major_activity_name"],
                        "description": ma["major_activity_description"],
                        "status": ma["status"],
                        "start_date": str(ma["start_date"]),
                        "end_date": str(ma["end_date"]),
                    },
                    "contributors": [],
                }

                # Find assigned dept
                assigned_dept = await conn.fetchrow(
                    """
                    SELECT d.id, d.department_name, d.department_description
                    FROM tasks_major_activity ma
                    LEFT JOIN basedata_department d ON ma.department_id = d.id
                    WHERE ma.id = $1
                    """,
                    ma["id"],
                )
                if assigned_dept:
                    majora_profile["assigned_dept"] = {
                        "id": str(assigned_dept["id"]),
                        "name": assigned_dept["department_name"],
                        "description": assigned_dept["department_description"],
                    }

                # Find ksi
                ksi_row = await conn.fetchrow(
                    """
                    SELECT ksi.id, ksi.ksi_name, ksi.ksi_description
                    FROM tasks_major_activity ma
                    JOIN tasks_kpi k ON ma.kpi_id = k.id
                    JOIN tasks_milestone m ON k.milestone_id = m.id
                    JOIN tasks_ksi ksi ON m.ksi_id = ksi.id
                    WHERE ma.id = $1
                    """,
                    ma["id"],
                )
                if ksi_row:
                    majora_profile["ksi"] = {
                        "id": str(ksi_row["id"]),
                        "name": ksi_row["ksi_name"],
                        "description": ksi_row["ksi_description"],
                    }

                # Contributors
                contributors = await conn.fetch(
                    """
                    SELECT DISTINCT p.id AS position_id, p.position_name, p.position_description,
                                    u.id AS user_id, u.first_name, u.last_name, u.email
                    FROM tasks_task t
                    LEFT JOIN basedata_position p ON t.position_id = p.id
                    LEFT JOIN users_user u ON p.id = u.position_id
                    WHERE t.major_activity_id = $1
                    """,
                    ma["id"],
                )
                for contrib in contributors:
                    majora_profile["contributors"].append(
                        {
                            "id": str(contrib["position_id"]),
                            "name": contrib["position_name"],
                            "description": contrib["position_description"],
                            "user": {
                                "id": str(contrib["user_id"])
                                if contrib["user_id"]
                                else "",
                                "full_name": f"{contrib['first_name']} {contrib['last_name']}"
                                if contrib["user_id"]
                                else "",
                                "email": contrib["email"] if contrib["user_id"] else "",
                            },
                        }
                    )

                documents.append(majora_profile)

            # ----------------------------
            # Task Profiles
            # ----------------------------
            tasks = await conn.fetch(
                """
                SELECT t.id, t.task_name, t.task_description, t.status, t.start_date, t.end_date,
                       d_assigned.id AS assigned_dept_id, d_assigned.department_name AS assigned_dept_name,
                       ksi.id AS ksi_id, ksi.ksi_name, ksi.ksi_description,
                       ma.id AS ma_id, ma.major_activity_name, ma.major_activity_description,
                       p.id AS posn_id, p.position_name, p.position_description,
                       u.id AS user_id, u.first_name, u.last_name, u.email
                FROM tasks_task t
                JOIN tasks_major_activity ma ON t.major_activity_id = ma.id
                JOIN tasks_kpi k ON ma.kpi_id = k.id
                JOIN tasks_milestone m ON k.milestone_id = m.id
                JOIN tasks_ksi ksi ON m.ksi_id = ksi.id
                LEFT JOIN basedata_department d_assigned ON t.department_id = d_assigned.id
                LEFT JOIN basedata_position p ON t.position_id = p.id
                LEFT JOIN users_user u ON p.id = u.position_id
                WHERE ksi.department_id = $1 OR ma.department_id = $1 OR t.department_id = $1
                """,
                dept_id,
            )
            for task in tasks:
                task_profile = {
                    "type": "task_profile",
                    "id": str(task["id"]),
                    "owning_dept": {
                        "id": str(dept_id),
                        "name": dept["department_name"],
                        "description": dept["department_description"],
                    },
                    "assigned_dept": {
                        "id": str(task["assigned_dept_id"])
                        if task["assigned_dept_id"]
                        else "",
                        "name": task["assigned_dept_name"]
                        if task["assigned_dept_name"]
                        else "",
                        "description": "",
                    },
                    "ksi": {
                        "id": str(task["ksi_id"]),
                        "name": task["ksi_name"],
                        "description": task["ksi_description"],
                    },
                    "majora": {
                        "id": str(task["ma_id"]),
                        "name": task["major_activity_name"],
                        "description": task["major_activity_description"],
                    },
                    "task": {
                        "id": str(task["id"]),
                        "name": task["task_name"],
                        "description": task["task_description"],
                        "status": task["status"],
                        "start_date": str(task["start_date"]),
                        "end_date": str(task["end_date"]),
                    },
                    "position": {
                        "id": str(task["posn_id"]) if task["posn_id"] else "",
                        "name": task["position_name"] if task["posn_id"] else "",
                        "description": task["position_description"]
                        if task["posn_id"]
                        else "",
                        "user": {
                            "id": str(task["user_id"]) if task["user_id"] else "",
                            "full_name": f"{task['first_name']} {task['last_name']}"
                            if task["user_id"]
                            else "",
                            "email": task["email"] if task["user_id"] else "",
                        },
                    },
                }
                documents.append(task_profile)

    finally:
        await conn.close()

    return documents
