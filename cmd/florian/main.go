package main

import (
	"florian/internal/cli"
	"fmt"
	"os"
)

var version = "0.2.0-dev"
var repository = ""

func main() {
	if err := cli.Run(os.Args[1:], version, repository); err != nil {
		fmt.Fprintln(os.Stderr, "florian:", err)
		os.Exit(1)
	}
}
