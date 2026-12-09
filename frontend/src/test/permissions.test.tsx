import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { can, canManageDocument } from "@/lib/permissions";
import { RoleBadge } from "@/components/ui/RoleBadge";
import type { DocumentItem, Permission, Role, User } from "@/api/types";

const PERMS: Record<Role, Permission[]> = {
  viewer: ["view_content", "chat"],
  member: ["view_content", "chat", "upload_documents"],
  manager: ["view_content", "chat", "upload_documents", "manage_all_documents", "manage_knowledge_bases"],
  admin: ["view_content", "chat", "upload_documents", "manage_all_documents", "manage_knowledge_bases", "manage_users"],
};
const user = (role: Role, id = "u1"): User =>
  ({ id, role, permissions: PERMS[role], email: "", full_name: "", is_active: true, created_at: "" });
const doc = (uploader: string) => ({ uploaded_by_id: uploader }) as DocumentItem;

describe("permissions", () => {
  it("reads permissions from the server-provided list", () => {
    expect(can(user("viewer"), "upload_documents")).toBe(false);
    expect(can(user("member"), "upload_documents")).toBe(true);
    expect(can(user("manager"), "manage_users")).toBe(false);
    expect(can(user("admin"), "manage_users")).toBe(true);
    expect(can(null, "chat")).toBe(false);
  });

  it("lets members manage only their own uploads", () => {
    expect(canManageDocument(user("member", "me"), doc("me"))).toBe(true);
    expect(canManageDocument(user("member", "me"), doc("someone"))).toBe(false);
    expect(canManageDocument(user("viewer", "me"), doc("me"))).toBe(false);
    expect(canManageDocument(user("manager", "me"), doc("someone"))).toBe(true);
  });

  it("renders a labelled role badge", () => {
    render(<RoleBadge role="manager" />);
    expect(screen.getByText("Manager")).toBeInTheDocument();
  });
});
