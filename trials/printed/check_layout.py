"""Compare local regions with known ink bounds, independently of model text."""
from reader import layout, png
from .replay import lab_image
from .score import read, overlap


def main():
    for name, words in read("reference.json").items():
        page = layout.prepare(*png.decode(lab_image(name)))
        scores = [overlap(box, word[1:]) for box, word in zip(page["regions"], words, strict=True)]
        print(f"{name}: {len(scores)} regions, mean overlap {sum(scores)/len(scores):.3f}, "
              f"minimum {min(scores):.3f}")
        if min(scores) < 0.90:
            raise ValueError("Check region alignment")


if __name__ == "__main__":
    main()
