/**
 * components/collections/CollectionList.tsx — Named collections list.
 *
 * Phase 6: basic CRUD only. Sharing deferred to Phase 12.
 */



export interface Collection {
  id: string;
  name: string;
  questionCount: number;
  lastModified: string;
}

interface CollectionListProps {
  collections: Collection[];
  onRename: (id: string, name: string) => void;
  onDelete: (id: string) => void;
  onOpen: (id: string) => void;
}

export function CollectionList({ collections, onRename, onDelete, onOpen }: CollectionListProps) {
  if (collections.length === 0) {
    return (
      <div className="text-center py-12 text-gray-500">
        <p>No collections yet.</p>
        <p className="text-sm mt-1">Create a collection to organise questions for a topic or class.</p>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {collections.map((col) => (
        <div
          key={col.id}
          className="flex items-center justify-between bg-white border border-gray-200 rounded-lg px-4 py-3"
        >
          <button
            className="flex-1 text-left"
            onClick={() => onOpen(col.id)}
          >
            <div className="font-medium text-gray-900">{col.name}</div>
            <div className="text-xs text-gray-500">
              {col.questionCount} question{col.questionCount !== 1 ? "s" : ""} — modified {col.lastModified}
            </div>
          </button>
          <div className="flex gap-2 ml-4">
            <button
              onClick={() => {
                const newName = window.prompt("Rename collection:", col.name);
                if (newName) onRename(col.id, newName);
              }}
              className="text-xs text-gray-500 hover:text-blue-600"
            >
              Rename
            </button>
            <button
              onClick={() => {
                if (window.confirm(`Delete collection "${col.name}"?`)) {
                  onDelete(col.id);
                }
              }}
              className="text-xs text-gray-500 hover:text-red-600"
            >
              Delete
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
