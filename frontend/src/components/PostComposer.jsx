import { useRef, useState } from "react";
import { toast } from "sonner";
import { Plus, Megaphone, Camera, ImageIcon, X } from "lucide-react";
import { api, apiError, fileUrl, uploadImage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";

export const CATEGORIES = ["Equipment", "Cleaning", "Electricity", "Water", "Safety", "Staff", "Other"];

export default function PostComposer({ gymId, onCreated, mode = "issue", triggerLabel, testId = "new-post-btn" }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [form, setForm] = useState({ title: "", description: "", category: "Equipment", image: null });
  const cameraRef = useRef(null);
  const galleryRef = useRef(null);
  const isNotice = mode === "announcement";

  const onPhoto = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setUploading(true);
    try {
      const url = await uploadImage(file);
      setForm((f) => ({ ...f, image: url }));
      toast.success("Photo attached");
    } catch (err) { toast.error(apiError(err)); } finally { setUploading(false); }
  };

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const { data } = await api.post("/posts", { ...form, gym_id: gymId, post_type: mode });
      onCreated(data);
      setForm({ title: "", description: "", category: "Equipment", image: null });
      setOpen(false);
      toast.success(isNotice ? "Notice posted to all members" : "Issue posted to your gym feed");
    } catch (e2) { toast.error(apiError(e2)); } finally { setBusy(false); }
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button className="bg-[#ccff00] text-black hover:bg-[#b3e600]" data-testid={testId}>
          {isNotice ? <Megaphone size={16} className="mr-1" /> : <Plus size={16} className="mr-1" />}
          {triggerLabel || (isNotice ? "Post notice" : "Report issue")}
        </Button>
      </DialogTrigger>
      <DialogContent className="border-zinc-800 bg-zinc-900">
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">
            {isNotice ? "Post a notice for your members" : "Report a gym issue"}
          </DialogTitle>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-3">
          <div><Label>Title</Label>
            <Input required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder={isNotice ? "Treadmill #3 under maintenance" : "What is the problem?"}
              data-testid="post-title-input" className="mt-1 bg-zinc-950" /></div>
          <div><Label>Description</Label>
            <Textarea required value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })}
              data-testid="post-description-input" className="mt-1 bg-zinc-950" /></div>
          <div><Label>Category</Label>
            <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}
              data-testid="post-category-select" className="mt-1 h-10 w-full rounded-md border border-zinc-800 bg-zinc-950 px-3 text-sm">
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select></div>
          <div>
            <Label>Photo (optional)</Label>
            <input ref={cameraRef} type="file" accept="image/*" capture="environment" onChange={onPhoto}
              className="hidden" data-testid="post-camera-input" />
            <input ref={galleryRef} type="file" accept="image/*" onChange={onPhoto}
              className="hidden" data-testid="post-photo-input" />
            {form.image ? (
              <div className="relative mt-2">
                <img src={fileUrl(form.image)} alt="attached" className="max-h-48 w-full rounded-md object-cover" data-testid="post-photo-preview" />
                <button type="button" onClick={() => setForm({ ...form, image: null })} data-testid="post-photo-remove-btn"
                  className="absolute right-2 top-2 rounded-full bg-black/70 p-1.5 text-white hover:bg-black">
                  <X size={14} />
                </button>
              </div>
            ) : (
              <div className="mt-2 grid grid-cols-2 gap-2">
                <Button type="button" variant="outline" disabled={uploading} className="border-zinc-700"
                  onClick={() => cameraRef.current?.click()} data-testid="post-take-photo-btn">
                  <Camera size={14} className="mr-1" /> Take photo
                </Button>
                <Button type="button" variant="outline" disabled={uploading} className="border-zinc-700"
                  onClick={() => galleryRef.current?.click()} data-testid="post-choose-photo-btn">
                  <ImageIcon size={14} className="mr-1" /> Choose photo
                </Button>
              </div>
            )}
            {uploading && <p className="mt-1 text-xs text-[#ccff00]">Uploading photo...</p>}
          </div>
          <Button type="submit" disabled={busy || uploading} className="w-full bg-[#ccff00] text-black" data-testid="post-submit-btn">
            {busy ? "Posting..." : isNotice ? "Post notice" : "Post issue"}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
