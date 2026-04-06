/**
 * Canvas.tsx — Main paper assembly canvas with drag-and-drop.
 *
 * Renders sections and questions in order. Supports:
 * - Drag-and-drop question reordering (using @dnd-kit)
 * - Auto-assigned sequential question numbering
 * - Marks indicator per question
 * - Delete button with multi-part group confirmation
 * - Section dividers with labels and marks
 */

import React from "react";
import {
  DndContext,
  DragEndEvent,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import {
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { useBuilderStore } from "../../store/builderStore";
import type { PaperQuestionResponse } from "../../types/paper_build";
import CanvasQuestion from "./CanvasQuestion";
import SectionHeader from "./SectionHeader";
import SectionManager from "./SectionManager";
import MarksCounter from "./MarksCounter";

// ---------------------------------------------------------------------------
// Sortable question wrapper
// ---------------------------------------------------------------------------

interface SortableQuestionProps {
  paperQuestion: PaperQuestionResponse;
  questionNumber: number;
  onRemove: (id: number) => void;
}

const SortableQuestion: React.FC<SortableQuestionProps> = ({
  paperQuestion,
  questionNumber,
  onRemove,
}) => {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: paperQuestion.id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  };

  return (
    <div ref={setNodeRef} style={style}>
      <CanvasQuestion
        paperQuestion={paperQuestion}
        questionNumber={questionNumber}
        questionStem={paperQuestion.question_text ?? undefined}
        questionType={paperQuestion.question_type ?? undefined}
        marks={paperQuestion.marks ?? undefined}
        onRemove={onRemove}
        dragHandleProps={{ ...attributes, ...listeners }}
      />
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main Canvas
// ---------------------------------------------------------------------------

const Canvas: React.FC = () => {
  const currentPaper = useBuilderStore((s) => s.currentPaper);
  const removeQuestion = useBuilderStore((s) => s.removeQuestion);
  const reorderQuestions = useBuilderStore((s) => s.reorderQuestions);
  const removeSection = useBuilderStore((s) => s.removeSection);
  const updateSection = useBuilderStore((s) => s.updateSection);

  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  );

  if (!currentPaper) {
    return (
      <div
        className="flex flex-col items-center justify-center h-full text-gray-400"
        data-testid="canvas-empty"
      >
        <svg className="h-16 w-16 mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={1}
            d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
          />
        </svg>
        <p className="text-lg font-medium">No paper loaded</p>
        <p className="text-sm mt-1">Create or load a paper to get started</p>
      </div>
    );
  }

  // Compute sequential question numbers across all sections
  let questionCounter = 1;
  const questionNumbers: Record<number, number> = {};
  const sortedSections = [...currentPaper.sections].sort(
    (a, b) => a.order_index - b.order_index
  );
  for (const section of sortedSections) {
    const sortedQuestions = [...section.questions].sort(
      (a, b) => a.order_index - b.order_index
    );
    for (const pq of sortedQuestions) {
      questionNumbers[pq.id] = questionCounter++;
    }
  }

  const handleDragEnd = async (event: DragEndEvent, sectionId: number) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;

    const section = currentPaper.sections.find((s) => s.id === sectionId);
    if (!section) return;

    const oldIndex = section.questions.findIndex((pq) => pq.id === active.id);
    const newIndex = section.questions.findIndex((pq) => pq.id === over.id);
    if (oldIndex === -1 || newIndex === -1) return;

    const reordered = [...section.questions.map((pq) => pq.id)];
    const [moved] = reordered.splice(oldIndex, 1);
    reordered.splice(newIndex, 0, moved);

    await reorderQuestions(sectionId, reordered);
  };

  const handleRemoveQuestion = async (sectionId: number, pqId: number) => {
    await removeQuestion(sectionId, pqId);
  };

  return (
    <div
      className="flex flex-col gap-4 p-4"
      data-testid="paper-canvas"
    >
      {/* Paper title */}
      <div className="pb-2 border-b border-gray-200">
        <h2 className="text-xl font-bold text-gray-900">{currentPaper.title}</h2>
        {currentPaper.board_attribution && (
          <p className="text-sm text-gray-500">{currentPaper.board_attribution}</p>
        )}
      </div>

      {/* Marks counter */}
      <MarksCounter />

      {/* Sections */}
      {sortedSections.length === 0 ? (
        <div
          className="py-8 text-center text-gray-400 border-2 border-dashed border-gray-200 rounded-lg"
          data-testid="canvas-no-sections"
        >
          <p className="text-sm">No sections yet — add a section to get started</p>
        </div>
      ) : (
        sortedSections.map((section) => (
          <div
            key={section.id}
            className="space-y-2"
            data-testid={`section-${section.id}`}
          >
            <SectionHeader
              sectionId={section.id}
              title={section.title}
              marks={section.marks}
              onRename={(sid, title) =>
                updateSection(sid, { title })
              }
              onDelete={(sid) => removeSection(sid)}
            />

            {/* Questions within section */}
            <DndContext
              sensors={sensors}
              collisionDetection={closestCenter}
              onDragEnd={(e) => handleDragEnd(e, section.id)}
            >
              <SortableContext
                items={section.questions.map((pq) => pq.id)}
                strategy={verticalListSortingStrategy}
              >
                <div className="space-y-2 pl-2">
                  {section.questions.length === 0 ? (
                    <div
                      className="py-4 text-center text-gray-400 text-sm border border-dashed border-gray-200 rounded-lg"
                      data-testid="section-empty"
                    >
                      Drag questions here from the browser panel
                    </div>
                  ) : (
                    [...section.questions]
                      .sort((a, b) => a.order_index - b.order_index)
                      .map((pq) => (
                        <SortableQuestion
                          key={pq.id}
                          paperQuestion={pq}
                          questionNumber={questionNumbers[pq.id] ?? 0}
                          onRemove={(id) =>
                            handleRemoveQuestion(section.id, id)
                          }
                        />
                      ))
                  )}
                </div>
              </SortableContext>
            </DndContext>
          </div>
        ))
      )}

      {/* Add section button */}
      <SectionManager onAddSection={() => {}} />
    </div>
  );
};

export default Canvas;
