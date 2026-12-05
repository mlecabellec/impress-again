;; graph_mask.wat - WebAssembly BFS hop-distance solver for impress-again dynamic slide masking.
;; Uses Compressed Sparse Row (CSR) undirected adjacency list in exported linear memory.
(module
  (memory (export "memory") 16)

  ;; compute_hops(n, start, max_hops, offsets_ptr, neighbors_ptr, dist_ptr, queue_ptr) -> visible_count
  ;; All pointer arguments are byte offsets aligned to 4 bytes (i32 arrays).
  (func (export "compute_hops")
    (param $n i32)
    (param $start i32)
    (param $max_hops i32)
    (param $offsets_ptr i32)
    (param $neighbors_ptr i32)
    (param $dist_ptr i32)
    (param $queue_ptr i32)
    (result i32)

    (local $i i32)
    (local $head i32)
    (local $tail i32)
    (local $u i32)
    (local $du i32)
    (local $e i32)
    (local $e_end i32)
    (local $v i32)
    (local $visible i32)

    ;; Guard invalid inputs
    (if (i32.or (i32.le_s (local.get $n) (i32.const 0))
                (i32.or (i32.lt_s (local.get $start) (i32.const 0))
                        (i32.ge_s (local.get $start) (local.get $n))))
      (then (return (i32.const 0)))
    )

    ;; Initialize dist[0..n-1] = -1
    (local.set $i (i32.const 0))
    (block $init_done
      (loop $init_loop
        (br_if $init_done (i32.ge_s (local.get $i) (local.get $n)))
        (i32.store
          (i32.add (local.get $dist_ptr) (i32.shl (local.get $i) (i32.const 2)))
          (i32.const -1))
        (local.set $i (i32.add (local.get $i) (i32.const 1)))
        (br $init_loop)
      )
    )

    ;; Seed BFS with start node
    (i32.store
      (i32.add (local.get $dist_ptr) (i32.shl (local.get $start) (i32.const 2)))
      (i32.const 0))
    (i32.store (local.get $queue_ptr) (local.get $start))
    (local.set $head (i32.const 0))
    (local.set $tail (i32.const 1))
    (local.set $visible (i32.const 1))

    ;; If max_hops <= 0, only start slide is visible
    (if (i32.le_s (local.get $max_hops) (i32.const 0))
      (then (return (local.get $visible)))
    )

    ;; BFS main loop
    (block $bfs_done
      (loop $bfs_loop
        (br_if $bfs_done (i32.ge_s (local.get $head) (local.get $tail)))

        ;; u = queue[head++]
        (local.set $u
          (i32.load (i32.add (local.get $queue_ptr) (i32.shl (local.get $head) (i32.const 2)))))
        (local.set $head (i32.add (local.get $head) (i32.const 1)))

        ;; du = dist[u]
        (local.set $du
          (i32.load (i32.add (local.get $dist_ptr) (i32.shl (local.get $u) (i32.const 2)))))

        ;; Expand neighbors only if du < max_hops
        (if (i32.lt_s (local.get $du) (local.get $max_hops))
          (then
            (local.set $e
              (i32.load (i32.add (local.get $offsets_ptr) (i32.shl (local.get $u) (i32.const 2)))))
            (local.set $e_end
              (i32.load (i32.add (local.get $offsets_ptr)
                                 (i32.shl (i32.add (local.get $u) (i32.const 1)) (i32.const 2)))))

            (block $edge_done
              (loop $edge_loop
                (br_if $edge_done (i32.ge_s (local.get $e) (local.get $e_end)))

                (local.set $v
                  (i32.load (i32.add (local.get $neighbors_ptr) (i32.shl (local.get $e) (i32.const 2)))))

                (if (i32.eq
                      (i32.load (i32.add (local.get $dist_ptr) (i32.shl (local.get $v) (i32.const 2))))
                      (i32.const -1))
                  (then
                    (i32.store
                      (i32.add (local.get $dist_ptr) (i32.shl (local.get $v) (i32.const 2)))
                      (i32.add (local.get $du) (i32.const 1)))
                    (i32.store
                      (i32.add (local.get $queue_ptr) (i32.shl (local.get $tail) (i32.const 2)))
                      (local.get $v))
                    (local.set $tail (i32.add (local.get $tail) (i32.const 1)))
                    (local.set $visible (i32.add (local.get $visible) (i32.const 1)))
                  )
                )

                (local.set $e (i32.add (local.get $e) (i32.const 1)))
                (br $edge_loop)
              )
            )
          )
        )

        (br $bfs_loop)
      )
    )

    (local.get $visible)
  )
)
